# Generated via dconf2nix: https://github.com/nix-community/dconf2nix
{ lib, ... }:

with lib.hm.gvariant;

{
  dconf.settings = {
    "bytestring-octal" = {
      digit = mkByteString ''\0017'';
      zero = mkByteString ''a\000b'';
    };

  };
}
