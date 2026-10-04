#!/usr/bin/env python3
"""Check the actual converter through Nix, GLib and isolated dconf readback.

Usage: bytestring-semantics.py CONVERTER NIXPKGS_LIB HM_GVARIANT GLIB_SO DCONF
Requires Python 3 and nix-instantiate on PATH, a Nixpkgs lib directory,
a Home Manager gvariant.nix serializer, GLib's shared library and dconf.
The semantic matrix needs the companion Home Manager bytestring fixes;
support for mkByteString alone does not imply that all cases will pass.
See test/README.md for invocation, dependency and coverage details.
Temporary files use TMPDIR. No desktop settings are written.
"""

import ctypes as C
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

converter, nixpkgs_lib, hm_gvariant, glib_so, dconf = sys.argv[1:]
glib = C.CDLL(glib_so)
for name, args, result in [
    ("g_variant_parse", [C.c_void_p, C.c_char_p, C.c_void_p, C.c_void_p, C.c_void_p], C.c_void_p),
    ("g_variant_get_type_string", [C.c_void_p], C.c_char_p),
    ("g_variant_equal", [C.c_void_p, C.c_void_p], C.c_int),
    ("g_variant_unref", [C.c_void_p], None),
]:
    fn = getattr(glib, name)
    fn.argtypes = args
    fn.restype = result


def run(args, **kwargs):
    return subprocess.check_output(args, text=True, **kwargs)


def equivalent(original, actual):
    values = []
    try:
        for text in [original, actual]:
            value = glib.g_variant_parse(None, text.encode(), None, None, None)
            assert value, ("GLib parse failed", text)
            values.append(value)
        assert glib.g_variant_get_type_string(values[0]) == glib.g_variant_get_type_string(values[1])
        assert glib.g_variant_equal(*values), (original, actual)
    finally:
        for value in values:
            glib.g_variant_unref(value)


# Each possible byte followed by each literal octal digit, including zero
# (which terminates the GLib bytestring), named escapes and high bytes.
# Prefix with 'a' so Nix indented-string whitespace stripping cannot obscure
# this octal regression (leading-space preservation is a separate issue).
cases = {
    f"byte-{byte}-{digit}": f"b'a\\{byte:03o}{digit}'"
    for byte in range(256)
    for digit in range(8)
}
cases.update({
    "reported-digit": r"b'\0017'",
    "reported-zero": r"b'a\0b'",
    "zero-alone": r"b'\0'",
    "zero-at-end": r"b'a\0'",
    "zero-before-escape": r"b'a\0\n'",
    "two-digit-octal": r"b'\0377'",
    "variant-digit": r"<b'\0017'>",
    "variant-zero": r"<b'a\0b'>",
    "empty": "b''",
    "escaped-backslash": r"b'\\0017'",
})
with tempfile.TemporaryDirectory(prefix="dconf2nix-bytestring-") as tmp:
    root = Path(tmp)
    source = "[bytestring]\n" + "".join(f"{key}={value}\n" for key, value in cases.items())
    module = root / "converted.nix"
    module.write_text(run([converter], input=source))
    # Use the real Home Manager serializer, not a stand-in mkByteString.
    expression = f'''let
      baseLib = import (builtins.toPath {json.dumps(nixpkgs_lib)});
      gv = import (builtins.toPath {json.dumps(hm_gvariant)}) {{ lib = baseLib; }};
      lib = baseLib // {{ hm.gvariant = gv; }};
      settings = (import {module} {{ inherit lib; }}).dconf.settings.bytestring;
    in builtins.mapAttrs (_: value: toString value) settings'''
    rendered = json.loads(run(["nix-instantiate", "--eval", "--strict", "--json", "--expr", expression]))
    assert set(rendered) == set(cases)
    for key, original in cases.items():
        equivalent(original, rendered[key])
    # Independent known-value references for the two reported bugs.
    equivalent(rendered["reported-digit"], "[byte 1, 55, 0]")
    equivalent(rendered["reported-zero"], "[byte 97, 0]")
    keyfiles = root / "keyfiles"
    keyfiles.mkdir()
    (keyfiles / "settings").write_text("[bytestring]\n" + "".join(f"{key}={value}\n" for key, value in rendered.items()))
    database = root / "database"
    run([dconf, "compile", str(database), str(keyfiles)])
    profile = root / "profile"
    profile.write_text(f"file-db:{database}\n")
    dumped = run([dconf, "dump", "/bytestring/"], env={**os.environ, "DCONF_PROFILE": str(profile)})
    readback = dict(line.split("=", 1) for line in dumped.splitlines() if "=" in line)
    assert set(readback) == set(cases)
    for key, original in cases.items():
        equivalent(original, readback[key])
    print(json.dumps({"cases": len(cases), "converter_nix_glib_equal": True,
                      "dconf_compile_readback_equal": True,
                      "reported_digit": rendered["reported-digit"],
                      "reported_zero": rendered["reported-zero"]}, indent=2))
