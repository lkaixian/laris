#!/usr/bin/env bash
# LARIS Enterprise @VERSION@ for Linux. To set it up or to update it:
#   sudo bash LARIS-Enterprise-@VERSION@-linux.run            (add --help for the choices)
# Below this text is the program itself, packed. This text checks it for damage, unpacks it in a temporary folder and starts its setup.
set -euo pipefail
VERSION='@VERSION@'
SUM='@SUM@'
SKIP=@SKIP@
say() { printf '%s\n' "$*"; }
die() { printf '%s\n' "$*" >&2; exit 1; }
packed() { tail -n +"$SKIP" -- "$0"; }

main() {
  case "${1:-}" in
    -h | --help) cat <<EOF
LARIS Enterprise $VERSION for Linux

  sudo bash $(basename -- "$0")            set LARIS up, or update the one on this computer. It asks before it changes anything
  bash $(basename -- "$0") --check         only check that this file is whole
  bash $(basename -- "$0") --unpack DIR    only unpack it, to look inside

Answers given at once, for a setup without questions:
  --folder DIR         where LARIS lives, with its settings and backups (/opt/laris)
  --domain NAME        the web address people will use, with HTTPS; or --no-tls for this computer only
  --business NAME  --owner-name NAME  --owner-user NAME  --owner-email ADDRESS
  --offline            never contact LARIS over the internet
  --yes                yes to every question
  --install-docker     install Docker without asking, when it is missing or too old (Ubuntu and Debian)
EOF
      return ;;
  esac
  [ "$(uname -s)" = Linux ] || die "This file is for Linux. For Windows, use the .exe from https://larisniaga.com/download/enterprise"
  [ -f "$0" ] || die "Save this file first, then run it: sudo bash LARIS-Enterprise-$VERSION-linux.run"
  local tool; for tool in tail tar gzip sha256sum mktemp awk sed; do command -v "$tool" >/dev/null || die "This computer has no $tool, which setup needs."; done
  [ "$(packed | sha256sum | cut -d' ' -f1)" = "$SUM" ] || die "This file is damaged or was not downloaded completely, so nothing was changed. Download it again from https://larisniaga.com/download/enterprise"
  case "${1:-}" in
    --check) say "This file is whole: LARIS Enterprise $VERSION."; return ;;
    --unpack) [ -n "${2:-}" ] || die "Say where: --unpack DIR"; mkdir -p "$2"; packed | tar -xz -C "$2"; say "Unpacked in $2."; return ;;
  esac
  DIR="$(mktemp -d)"; trap 'rm -rf "$DIR"' EXIT
  packed | tar -xz -C "$DIR" --strip-components=1 --no-same-owner
  bash "$DIR/enterprise/laris.sh" setup "$@"
}
main "$@"
exit
