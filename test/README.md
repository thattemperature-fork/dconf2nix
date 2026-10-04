# Tests

The normal Cabal test suite includes the `bytestring-octal` converter golden.
The repository's GitHub Actions workflow runs:

```sh
nix-shell --run "nix-build-uncached default.nix" nix/ci.nix
```

This builds with the repository's pinned Nixpkgs/GHC and runs the Haskell
parser and golden tests. It does **not** run `bytestring-semantics.py`.
`nix-build` also builds the package and runs its Cabal check phase.

## Optional bytestring semantic matrix

```sh
python3 test/bytestring-semantics.py \
  /absolute/path/to/dconf2nix \
  /absolute/path/to/nixpkgs/lib \
  /absolute/path/to/home-manager/modules/lib/gvariant.nix \
  /absolute/path/to/libglib-2.0.so.0 \
  /absolute/path/to/dconf
```

Run from the repository root. Dependencies are Python 3 (standard library
only), `nix-instantiate` on PATH, a built converter, Nixpkgs' library, the real
Home Manager GVariant serializer, the GLib shared library, and the dconf CLI.
Pass absolute paths. Set `TMPDIR` if temporary files must use a particular
scratch directory. Do not run Python with `-O`, which disables assertions.

The full matrix requires the companion Home Manager bytestring serialization
fixes (notably correct embedded-NUL semantics). Merely having `mkByteString`
is insufficient. Pin that serializer to an immutable commit/snapshot when
reporting results; a passing run with a patched serializer is not evidence of
compatibility with unmodified Home Manager. No Home Manager or Python dependency
is added to the normal build/CI by this optional script.

The script converts all byte values followed by each octal digit, plus explicit
regressions and variant-wrapped examples. It imports the generated Nix function
with the real serializer, compares GVariant types and values using GLib, writes
a keyfile, runs `dconf compile`, and compares an isolated `file-db:` readback.
The two reported regressions also have independent byte-array references.
It does not activate desktop settings or use the user's dconf database.

This is direct generated-function/serializer evaluation, **not** evaluation of
the complete Home Manager module system or its dconf keyfile generator. It does
not test module merging. Exhaustive cases start with `a` to isolate octal
encoding from the separate Nix indented-string leading-whitespace issue.
Unsupported syntax and leading-whitespace preservation are outside this fix.
