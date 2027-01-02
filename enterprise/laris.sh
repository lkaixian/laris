#!/usr/bin/env bash
# LARIS Enterprise: one tool to install, check, change, update, back up and remove your own LARIS server (docs/ENTERPRISE.md).
#   ./enterprise/laris.sh help
# Needs Linux (or macOS) with Docker and the Docker Compose plugin. It never sends anything anywhere except what Docker downloads and
# (unless you set it up as offline) the licence check of the app and, once a night, the question to our site whether there is a newer version.
set -euo pipefail
umask 022  # the containers run as other users and must be able to read the program; secrets set their own, stricter mode
FROM="$PWD"  # where the person was when they typed the command: a file they name is looked for there
use_root() { ROOT="$1"; ENVF="$ROOT/.env"; PREV="$ROOT/.previous"; cd "$ROOT"; }  # the folder of the installation this run works on
use_root "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
YES="${LARIS_YES:-0}"  # LARIS_YES=1 answers every yes/no question with yes (for scripts); the typed word of a destructive step is still needed
B='' R='' G='' Y='' N=''
if [ -t 1 ]; then B=$'\033[1m' R=$'\033[31m' G=$'\033[32m' Y=$'\033[33m' N=$'\033[0m'; fi

say() { printf '%s\n' "$*"; }
ok() { printf '%s%s%s\n' "$G" "$*" "$N"; }
warn() { printf '%s%s%s\n' "$Y" "$*" "$N" >&2; }
die() { printf '%s%s%s\n' "$R" "$*" "$N" >&2; exit 1; }
zone() { local z; z="$(timedatectl show -p Timezone --value 2>/dev/null || true)"; [ -n "$z" ] || z="$(readlink -f /etc/localtime 2>/dev/null | sed -n 's|.*/zoneinfo/||p')"; echo "${z:-UTC}"; }  # the time zone of this server
dc() {  # backup times follow the clock of this server, unless LARIS_TZ in .env says otherwise
  if [ -z "${LARIS_TZ:-}" ] && [ -z "$(env_get LARIS_TZ)" ]; then LARIS_TZ="$(zone)"; export LARIS_TZ; fi
  docker compose "$@"
}
installed() { [ -f "$ENVF" ]; }
path_file() { if [ "$(id -u)" = 0 ]; then echo /usr/local/bin/laris; else echo "$HOME/.local/bin/laris"; fi; }
ME="$ROOT/enterprise/laris.sh"; if grep -qsF "$ME" /usr/local/bin/laris "$HOME/.local/bin/laris"; then ME=laris; fi  # what people have to type
need_installed() { installed || die "LARIS is not installed here yet. Run: $ME install"; }

ask() {  # ask "question" "default" -> answer (the default when --yes or when nothing is typed)
  local a=""
  if [ "$YES" = 1 ] || [ ! -t 0 ]; then echo "$2"; return; fi
  read -r -p "$1 [$2]: " a </dev/tty
  echo "${a:-$2}"
}
confirm() {  # confirm "question" -> 0 for yes; with --yes it is yes
  [ "$YES" = 1 ] && return 0
  local a=""
  read -r -p "$1 (y/N): " a </dev/tty || return 1
  [[ "$a" =~ ^[Yy]$ ]]
}
typed() {  # typed "word" "what happens": a destructive step needs the word typed out; --yes does not skip this one unless the word was given with --confirm
  [ "${CONFIRM:-}" = "$1" ] && return 0
  [ "$YES" = 1 ] && die "$2 needs --confirm $1 as well as --yes"
  local a=""
  read -r -p "$2 Type \"$1\" to go on: " a </dev/tty || return 1
  [ "$a" = "$1" ]
}

# ---------------------------------------------------------------- settings in .env (one KEY='value' per line)
env_get() { [ -f "$ENVF" ] || return 0; awk -F= -v k="$1" '$1==k { v=substr($0, length(k)+2); gsub(/^'\''|'\''$/, "", v); print v; exit }' "$ENVF"; }
env_set() {
  case "$2" in *"'"* | *$'\n'*) die "a setting cannot contain a single quote or a line break" ;; esac
  [[ "$1" =~ ^[A-Z][A-Z0-9_]*$ ]] || die "a setting name is capital letters, digits and underscores: $1"
  touch "$ENVF"; chmod 600 "$ENVF"
  local tmp; tmp="$(mktemp "$ENVF.XXXXXX")"
  K="$1" V="$2" awk -F= 'BEGIN{k=ENVIRON["K"]; v=ENVIRON["V"]; done=0} $1==k { print k "='\''" v "'\''"; done=1; next } { print } END { if (!done) print k "='\''" v "'\''" }' "$ENVF" > "$tmp"
  chmod 600 "$tmp"; mv "$tmp" "$ENVF"
}
env_once() { [ -n "$(env_get "$1")" ] || env_set "$1" "$2"; }  # a new password would lock LARIS out of a database that already exists
env_unset() { [ -f "$ENVF" ] || return 0; local tmp; tmp="$(mktemp "$ENVF.XXXXXX")"; awk -F= -v k="$1" '$1!=k' "$ENVF" > "$tmp"; chmod 600 "$tmp"; mv "$tmp" "$ENVF"; }
secret() { if command -v openssl >/dev/null; then openssl rand -hex 24; else head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n'; fi; }

# ---------------------------------------------------------------- checks
ENGINE_MIN=24.0 COMPOSE_MIN=2.20 DOCKER_HELP=https://docs.docker.com/engine/install/
at_least() { [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -1)" = "$2" ]; }  # at_least have need
docker_state() {  # one word: ok, missing, podman, off, denied, old or nocompose
  local e c
  command -v docker >/dev/null || { echo missing; return; }
  if docker --version 2>/dev/null | grep -qi podman; then echo podman; return; fi
  e="$(docker version --format '{{.Server.Version}}' 2>/dev/null)" || e=""
  if [ -z "$e" ]; then if [ -S /var/run/docker.sock ] && [ ! -w /var/run/docker.sock ]; then echo denied; else echo off; fi; return; fi
  at_least "$e" "$ENGINE_MIN" || { echo old; return; }
  c="$(docker compose version --short 2>/dev/null)" || c=""
  [ -n "$c" ] || { echo nocompose; return; }
  if at_least "${c#v}" "$COMPOSE_MIN"; then echo ok; else echo old; fi
}
has_systemd() { [ -d /run/systemd/system ]; }

need_docker() {  # Docker is there, runs and is new enough; else say what is wrong and offer to put it right
  local s; s="$(docker_state)"
  case "$s" in
    ok) return 0 ;;
    denied) die "Your user may not use Docker. Run this with sudo." ;;
    off)
      { has_systemd && [ "$(id -u)" = 0 ]; } || die "Docker is installed but does not run. Start it and try again: sudo systemctl enable --now docker"
      confirm "Docker is installed but does not run. Start it now, and every time this computer starts?" || die "LARIS needs Docker, so nothing was changed."
      start_docker || die "Docker does not start, so nothing was changed. The lines above say why."
      s="$(docker_state)"; [ "$s" = off ] && die "Docker does not start. See why: journalctl -u docker" ;;
  esac
  case "$s" in
    ok) return 0 ;;
    missing) say "LARIS runs in Docker, and this computer does not have Docker yet." ;;
    podman) say "The docker command on this computer is Podman. LARIS needs Docker itself." ;;
    old) say "Docker on this computer is too old for LARIS. It needs Docker $ENGINE_MIN with Compose $COMPOSE_MIN, or newer." ;;
    nocompose) say "Docker is here, but its Compose part is missing." ;;
  esac
  install_docker
  s="$(docker_state)"; [ "$s" = ok ] || die "Docker still does not work here ($s). Follow $DOCKER_HELP and then run this again."
}

os_field() { ( . /etc/os-release 2>/dev/null; case "$1" in id) echo "${ID:-}" ;; code) echo "${UBUNTU_CODENAME:-${VERSION_CODENAME:-}}" ;; esac ); }
install_docker() {  # Docker's own packages from Docker's own address, after a yes
  local id code n; id="$(os_field id)"; code="$(os_field code)"
  case "$id" in ubuntu | debian) ;; *) die "On this system you install it yourself: $DOCKER_HELP  Then run this again." ;; esac
  [ "$(id -u)" = 0 ] || die "Run this with sudo, and it can install Docker for you. Or do it yourself: $DOCKER_HELP"
  if command -v snap >/dev/null && snap list docker >/dev/null 2>&1; then die "This Docker came as a snap, which cannot open the folder of LARIS. If nothing else here uses it, remove it (sudo snap remove docker) and run this again."; fi
  say "It can be installed now, from Docker's own address (download.docker.com). It is free on a server."
  n="$(docker ps -q 2>/dev/null | wc -l)" || n=0
  if [ "$n" -gt 0 ]; then warn "Other programs on this computer use Docker: $n are running. They stop for a few minutes. Those that are not set to start by themselves stay off."; fi
  if [ "${INSTALL_DOCKER:-0}" != 1 ]; then
    [ "$YES" != 1 ] || die "Nothing was changed. To let setup install Docker without asking, add --install-docker."
    confirm "Install Docker?" || die "LARIS needs Docker, so nothing was changed. To do it yourself: $DOCKER_HELP"
  fi
  apt_docker "$id" "$code" || die "Docker could not be installed: see the message above. Follow $DOCKER_HELP and then run this again."
  if has_systemd; then start_docker || die "Docker is installed, but it does not start. LARIS was not installed. The lines above say why."; fi
  ok "Docker is installed."
}
start_docker() {  # after one Docker replaced another, what is left of the old one can hold the new one back: then stop every part, forget the failures and start again
  systemctl enable docker >/dev/null 2>&1 || true
  systemctl start docker 2>/dev/null && return 0
  systemctl stop docker docker.socket containerd 2>/dev/null || true
  systemctl daemon-reload || true
  systemctl reset-failed docker docker.socket containerd 2>/dev/null || true
  systemctl start containerd 2>/dev/null || true
  systemctl start docker 2>/dev/null && return 0
  warn "Docker does not start. Its own last words:"
  journalctl -u docker -n 12 --no-pager -o cat >&2 || true
  return 1
}
apt_docker() {  # the steps of docs.docker.com/engine/install/ubuntu and /debian
  local new=(docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin) old=() p
  export DEBIAN_FRONTEND=noninteractive
  apt-get -qq update && apt-get -qq install -y ca-certificates curl >/dev/null || return 1
  curl -fsS -o /dev/null --max-time 20 "https://download.docker.com/linux/$1/dists/$2/Release" || { warn "Docker has nothing for this version of $1 ($2), or its address download.docker.com cannot be reached."; return 1; }
  if ! grep -rqs download.docker.com /etc/apt/sources.list /etc/apt/sources.list.d; then
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL "https://download.docker.com/linux/$1/gpg" -o /etc/apt/keyrings/docker.asc || return 1
    chmod a+r /etc/apt/keyrings/docker.asc
    printf 'Types: deb\nURIs: https://download.docker.com/linux/%s\nSuites: %s\nComponents: stable\nArchitectures: %s\nSigned-By: /etc/apt/keyrings/docker.asc\n' "$1" "$2" "$(dpkg --print-architecture)" > /etc/apt/sources.list.d/docker.sources
    apt-get -qq update || return 1
  fi
  for p in docker.io docker-compose docker-compose-v2 docker-doc docker-buildx podman-docker containerd runc; do if dpkg -s "$p" 2>/dev/null | grep -q '^Status: .* installed'; then old+=("$p"); fi; done
  apt-get -qq install -y --download-only "${new[@]}" ${old[@]+"${old[@]/%/-}"} >/dev/null || return 1  # everything is here before anything is taken away
  if [ "${#old[@]}" -gt 0 ]; then apt-get -qq remove -y "${old[@]}" >/dev/null || return 1; fi  # its containers and their data stay in /var/lib/docker
  apt-get -qq install -y "${new[@]}" >/dev/null
}

preflight() {
  need_docker
  command -v curl >/dev/null || die "This needs curl. Install it first, for example: sudo apt install curl"
  local free_kb; free_kb="$(df -Pk "$ROOT" | awk 'NR==2{print $4}')"
  [ "${free_kb:-0}" -ge 5000000 ] || die "Less than 5 GB of free disk space here. LARIS needs room for the database, the images and the backups."
  if [ -r /proc/meminfo ]; then
    local mem_kb; mem_kb="$(awk '/MemTotal/{print $2}' /proc/meminfo)"
    [ "${mem_kb:-0}" -ge 1500000 ] || warn "This machine has under 1.5 GB of memory. LARIS will run but slowly; 2 GB or more is better."
  fi
}

wait_ready() {  # wait_ready seconds
  local i=0 max="${1:-300}"
  printf 'Waiting for LARIS to start'
  until curl -fsS -o /dev/null --max-time 4 http://127.0.0.1:5000/ready 2>/dev/null; do
    i=$((i + 3)); printf '.'
    [ "$i" -lt "$max" ] || { echo; return 1; }
    sleep 3
  done
  echo; return 0
}

rank() {  # 2026.0.0.ALPHA is 2026.0.0.0, then .BETA, then .RC, then 2026.0.0 itself as 2026.0.0.3
  local n="${1%%.[A-Z]*}" s=3
  case "$1" in *.ALPHA) s=0 ;; *.BETA) s=1 ;; *.RC) s=2 ;; esac
  while [[ "$n" != *.*.* ]]; do n="$n.0"; done
  echo "$n.$s"
}
newer() { printf '%s %s\n%s %s\n' "$(rank "$1")" "$1" "$(rank "$2")" "$2" | sort -V | tail -1 | cut -d' ' -f2; }  # the higher of two versions
version() { [ -f "$ROOT/VERSION" ] && cat "$ROOT/VERSION" || echo unknown; }
public_url() { local d; d="$(env_get DOMAIN)"; [ -n "$d" ] || d="$(env_get ANYWHERE)"; if [ -n "$d" ]; then echo "https://$d"; else echo "http://127.0.0.1:5000"; fi; }

# ---------------------------------------------------------------- install
cmd_install() {
  local domain="" tls=1 pubkey="" cloud="https://larisniaga.com" offline=0 owner_user="owner" biz="" owner_name="" owner_email="" force=0 signin=0 used=0
  while [ $# -gt 0 ]; do case "$1" in
    --domain) domain="$2"; shift 2 ;;
    --no-tls) tls=0; shift ;;
    --public-key) pubkey="$2"; shift 2 ;;
    --public-key-file) pubkey="$(tr -d ' \r\n' < "$2")"; shift 2 ;;
    --cloud-url) cloud="$2"; shift 2 ;;
    --offline) offline=1; shift ;;
    --business) biz="$2"; shift 2 ;;
    --owner-name) owner_name="$2"; shift 2 ;;
    --owner-user) owner_user="$2"; shift 2 ;;
    --owner-email) owner_email="$2"; shift 2 ;;
    --signin) signin=1; shift ;;
    --force) force=1; shift ;;
    --yes) YES=1; shift ;;
    --install-docker) INSTALL_DOCKER=1; shift ;;
    *) die "unknown option for install: $1" ;;
  esac; done
  preflight
  if installed && [ "$force" = 0 ]; then die "LARIS is already installed here (.env exists). To change a setting use: $ME config set NAME value"; fi
  if ! installed && docker volume inspect laris_db >/dev/null 2>&1; then
    die "This computer already holds a LARIS database, but its settings (the file .env) are not in $ROOT. Install in the folder LARIS was in before: only those settings open that database."
  fi
  say "${B}LARIS Enterprise $(version): install${N}"

  [ -n "$pubkey" ] || { [ -f "$ROOT/enterprise/license_public.key" ] && pubkey="$(tr -d ' \r\n' < "$ROOT/enterprise/license_public.key")"; } || true
  if [ "$signin" = 1 ] || { [ -z "$owner_email" ] && [ -z "$(signed email)" ] && [ "$offline" = 0 ] && [ "$YES" != 1 ] && [ -t 0 ] &&
      [[ "$(ask "Sign in with your LARIS account in a browser? The rest is then filled in (y/n)" y)" =~ ^[Yy] ]]; }; then ( cmd_signin "$cloud" ) || say "Going on without signing in."; fi
  if [ -n "$owner_email" ] && [ "$(signed email)" != "$(tr '[:upper:]' '[:lower:]' <<< "$owner_email")" ]; then rm -f "$ACCOUNT"; fi  # that sign-in was somebody else's
  owner_email="${owner_email:-$(signed email)}"; biz="${biz:-$(signed business)}"; owner_name="${owner_name:-$(signed name)}"; pubkey="${pubkey:-$(signed public_key)}"
  [ -n "$pubkey" ] || pubkey="$(ask "Licence public key (the text we sent with your licence)" "")"
  [ -n "$pubkey" ] || die "A licence public key is needed: it is how this server checks your licence. Pass --public-key <text> or --public-key-file <file>. No licence yet? Ask us: https://larisniaga.com/#/enterprise/ask or larisniagaofficial@gmail.com"
  [[ "$pubkey" =~ ^[A-Za-z0-9+/=]{40,48}$ ]] || die "That does not look like a licence public key (it is 44 letters and digits ending in =)."

  if [ "$tls" = 1 ] && [ -z "$domain" ]; then
    domain="$(ask "Web address for LARIS, for example laris.yourcompany.com (empty = local only, no HTTPS)" "")"
    [ -n "$domain" ] || tls=0
  fi
  if [ "$tls" = 1 ]; then
    [[ "$domain" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]] || die "That web address is not valid: use only letters, digits, dots and hyphens, with no https:// in front."
  fi
  [ -n "$biz" ] || biz="$(ask "Business name" "My Business")"
  [ -n "$owner_name" ] || owner_name="$(ask "Owner's name" "Owner")"
  [ -n "$owner_user" ] || owner_user="owner"
  [ -n "$owner_email" ] || owner_email="$(ask "Owner's email (the address your licence key was issued to)" "")"
  [[ "$owner_email" =~ ^[^@\ ]+@[^@\ ]+\.[^@\ ]+$ ]] || die "The licence is bound to the owner's email, so a valid address is needed (--owner-email)."
  local owner_pw; owner_pw="$(secret)"

  touch "$ROOT/.setup"  # while this is here, setting up is not finished (cmd_setup goes on)
  touch "$ENVF"; chmod 600 "$ENVF"
  env_once POSTGRES_PASSWORD "$(secret)"
  env_once LARIS_APP_PASSWORD "$(secret)"
  env_once SECRET_KEY "$(secret)$(secret)"
  env_set LICENSE_PUBLIC_KEY "$pubkey"
  env_set SCHEDULER 1
  env_set TRUST_PROXY 1
  env_set SIGNUP_OFF 1  # nobody can create a business on your server by themselves: people join by invitation from the owner
  if [ "$tls" = 1 ]; then
    env_set DOMAIN "$domain"; env_set COMPOSE_PROFILES tls; env_set APP_PUBLIC_URL "https://$domain"
  else
    env_set APP_PUBLIC_URL "http://127.0.0.1:5000"
  fi
  if [ "$offline" = 0 ] && [ -n "$cloud" ]; then
    [[ "$cloud" =~ ^https://[A-Za-z0-9.-]+(:[0-9]+)?$ ]] || die "The licence service address must start with https:// and have no path."
    env_set LARIS_CLOUD_URL "$cloud"
  fi
  ok "Settings saved in .env (readable by you only)."

  mkdir -p backup-config; chmod 700 backup-config
  say "Building and starting LARIS. The first time this takes several minutes."
  dc build --pull app backup db 2>&1 | tail -n 3
  dc up -d
  wait_ready 420 || { warn "LARIS did not become ready in time. Run: $ME logs app"; exit 1; }

  FIRST_OWNER_PASSWORD="$owner_pw" dc exec -T -e FIRST_OWNER_PASSWORD app python scripts/first_owner.py "$biz" "$owner_name" "$owner_user" --email "$owner_email" || die "The first owner could not be created: see the message above."

  dc exec -T backup bash /backup.sh /backups >/dev/null 2>&1 && ok "First backup taken." || warn "The first backup did not run: $ME logs backup"

  rm -f "$ROOT/.setup"; write_timer; write_watch
  if [ -n "$(signed key)" ]; then ( cmd_licence "$(signed key)" ) && { used=1; wait_ready 120 || true; } || warn "The licence was not put in. Try again: $ME signin"; fi
  if [ ! -e "$(path_file)" ]; then
    say ""; say "Add the laris command to your terminal? $PATH_TEXT"
    if confirm "Add it?"; then cmd_path on; ME=laris; fi
  fi
  ok "LARIS is running."
  say ""
  say "${B}Open:${N}      $(public_url)"
  say "${B}Sign in:${N}   user name ${B}$owner_user${N}   password ${B}$owner_pw${N}   (shown once: change it under Account, and keep it safe)"
  say ""
  say "Next:"
  if [ "$used" = 1 ]; then say "  1. Sign in. Your licence is in use already."; else say "  1. $ME signin   (fetches your licence from your LARIS account)  or sign in to LARIS, open Licence and paste the key (it is bound to $owner_email)."; fi
  say "  2. $ME ai cloud     (AI features through LARIS Cloud, after the key is activated), or another service: $ME ai add --help"
  say "  3. $ME places       (a second place for backups, on another disk or online: strongly recommended)"
  say "  4. $ME doctor       (checks everything and says how to fix what is wrong)"
  if [ "$tls" = 1 ]; then say "  HTTPS needs $domain to point at this machine and ports 80 and 443 to reach it; Caddy then gets the certificate by itself."; fi
}

# ---------------------------------------------------------------- where it lives
FOLDER=/opt/laris
where_installed() {  # the folder of the LARIS on this computer, or nothing: from its containers, the laris command, the usual folder
  local d
  { docker ps -a --filter label=com.docker.compose.project=laris --format '{{.Label "com.docker.compose.project.working_dir"}}' 2>/dev/null || true
    sed -n 's#^exec \(.*\)/enterprise/laris\.sh .*#\1#p' /usr/local/bin/laris "$HOME/.local/bin/laris" 2>/dev/null || true
    echo "$FOLDER"; } | while read -r d; do if [ -f "$d/.env" ] && [ -f "$d/enterprise/laris.sh" ]; then echo "$d"; break; fi; done || true
}
writable() { local p="$1"; while [ ! -e "$p" ]; do p="$(dirname "$p")"; done; [ -w "$p" ]; }
with_root() {  # with_root script arguments: the same again as administrator
  [ "$(id -u)" != 0 ] && command -v sudo >/dev/null || die "This needs administrator rights. Run it again with sudo."
  warn "This needs administrator rights: the system may ask for your password."
  exec sudo LARIS_YES="$YES" bash "$@"
}
good_folder() {  # good_folder path: a whole path, and nothing in it that we would write over
  [[ "$1" =~ ^/[A-Za-z0-9._/@+-]+$ ]] || die "Give the whole folder, starting with / and without spaces. For example: $FOLDER"
  case "$1/" in *//* | */../* | */./*) die "Write the folder without // and without dots alone: $1" ;; esac
  if [ -e "$1" ] && [ ! -d "$1" ]; then die "$1 is a file, not a folder."; fi
  if [ -d "$1" ] && [ -n "$(ls -A "$1")" ] && ! { [ -f "$1/enterprise/laris.sh" ] && [ ! -f "$1/.env" ]; }; then die "$1 already holds other files. Choose an empty folder or a new one."; fi
}

cmd_setup() {  # started from an unpacked release: puts LARIS in its folder and installs it there, or updates the one that is here
  local to="" rest=() from="$ROOT" there have new; new="$(version)"
  while [ $# -gt 0 ]; do case "$1" in
    --folder) to="$2"; shift 2 ;; --yes) YES=1; shift ;; --install-docker) INSTALL_DOCKER=1; rest+=("$1"); shift ;; *) rest+=("$1"); shift ;;
  esac; done
  say "${B}LARIS Enterprise $new: setup${N}"
  there="$(where_installed)"
  if [ -n "$there" ]; then
    writable "$there/.env" || with_root "$from/enterprise/laris.sh" setup ${rest[@]+"${rest[@]}"}
    if [ -f "$there/.setup" ]; then
      say "Setting up stopped half way in $there. It goes on from there."
      copy_code "$from" "$there"; exec env LARIS_YES="$YES" bash "$there/enterprise/laris.sh" install --force ${rest[@]+"${rest[@]}"}
    fi
    use_root "$there"; ME="$there/enterprise/laris.sh"; preflight; have="$(version)"
    say "LARIS $have is already in $there."
    if [ "$have" = "$new" ]; then say "This file has the same version, so nothing was changed. To mend LARIS: $ME repair"; return 0; fi
    [ "$(newer "$have" "$new")" = "$new" ] || die "It is newer than this file ($new), so nothing was changed."
    confirm "Update it to $new? Your data and settings stay." || die "Cancelled, nothing changed."
    put_version "$from"; return
  fi
  [ -n "$to" ] || to="$(ask "Folder for LARIS, its settings and its backups" "$FOLDER")"; to="${to%/}"
  good_folder "$to"
  writable "$to" || with_root "$from/enterprise/laris.sh" setup --folder "$to" ${rest[@]+"${rest[@]}"}
  preflight
  mkdir -p "$to"; copy_code "$from" "$to"
  exec env LARIS_YES="$YES" bash "$to/enterprise/laris.sh" install ${rest[@]+"${rest[@]}"}
}

cmd_move() {  # the whole installation to another folder; the database is in Docker and stays where it is
  need_installed
  local to="${1:-}" from="$ROOT" need free dump; to="${to%/}"
  [ -n "$to" ] || die "usage: move /the/new/folder   (LARIS is in $from now)"
  case "$to/" in "$from/"*) die "Choose a folder outside $from." ;; esac
  case "$from/" in "$to/"*) die "Choose a folder that does not hold $from." ;; esac
  good_folder "$to"
  if [ -d "$to" ] && [ -n "$(ls -A "$to")" ]; then die "$to already holds other files. Choose an empty folder or a new one."; fi
  if ! writable "$to" || [ -n "$(find "$from" ! -readable -print -quit 2>/dev/null)" ]; then with_root "$from/enterprise/laris.sh" move "$to"; fi  # the backups belong to the administrator
  preflight
  mkdir -p "$to"
  need="$(du -sk "$from" | cut -f1)"; free="$(df -Pk "$to" | awk 'NR==2{print $4}')"
  [ "$free" -gt $((need + 1000000)) ] || die "There is not enough free space for $to."
  say "LARIS moves from $from to $to. It is off for a few minutes."
  confirm "Move it?" || die "Cancelled, nothing changed."
  dump="$(fresh_dump)"; ok "Backed up to $dump"
  dc stop
  if cp -a "$from/." "$to/" && use_root "$to" && dc up -d && wait_ready 240; then
    mv "$from/.env" "$from/.env.moved"; echo "$to" > "$from/.moved"  # the old folder must never start a second LARIS on the same database
    local f; for f in /usr/local/bin/laris "$HOME/.local/bin/laris" "$(getent passwd "${SUDO_USER:-root}" 2>/dev/null | cut -d: -f6)/.local/bin/laris"; do
      if grep -qsF "$from/enterprise/laris.sh" "$f"; then write_command "$f"; fi
    done
    write_timer; write_watch; ok "LARIS now lives in $to."
    say "The old folder $from is not used any more. It still holds your settings and older backups: delete it once you have seen that all is well."
  else
    warn "LARIS did not start in $to, so it goes back to $from."
    use_root "$from"; dc up -d; if wait_ready 240; then ok "LARIS runs in $from as before."; else warn "Not ready yet: $ME doctor"; fi
    say "The unfinished copy is in $to."; exit 1
  fi
}

# ---------------------------------------------------------------- everyday
cmd_status() {
  need_installed
  say "${B}LARIS Enterprise $(version)${N}  at  $(public_url)"
  dc ps --format 'table {{.Service}}\t{{.Status}}' || true
  if curl -fsS -o /dev/null --max-time 5 http://127.0.0.1:5000/ready 2>/dev/null; then ok "The app answers and the database is reachable."; dc exec -T app python scripts/overview.py 2>/dev/null || true; mended; else warn "The app does not answer on /ready: $ME doctor"; fi
  tell_newer
}

cmd_usage() {  # what takes the space, and how every backup place is doing (scripts/usage.py)
  need_installed
  local disk image kb
  disk="$(df -Pk "$ROOT" | awk 'NR==2{printf "%.0f %.0f", $4*1024, $2*1024}')"
  image="$(docker image inspect --format '{{.Size}}' $(dc images -q 2>/dev/null) 2>/dev/null | awk '{s+=$1} END {printf "%.0f", s}')"
  kb="$(du -sk backups 2>/dev/null | cut -f1)" || true
  dc exec -T app python scripts/usage.py --part "program=${image:-0}" --part "backups=$((${kb:-0} * 1024))" --free "${disk% *}" --total "${disk#* }" "$@"
}

cmd_doctor() {
  need_installed
  local bundle=0; [ "${1:-}" = "--bundle" ] && bundle=1
  local bad=0
  say "${B}Host checks${N}"
  docker info >/dev/null 2>&1 && ok "[PASS] Docker is running" || { warn "[FAIL] Docker is not running"; bad=1; }
  if has_systemd && [ "$(systemctl is-enabled docker 2>/dev/null)" = disabled ]; then warn "[WARN] Docker does not start with this computer, so after a restart LARIS stays off. Mend it: sudo $ME startup on"; fi
  local svc
  for svc in db app backup; do
    if dc ps --status running --services 2>/dev/null | grep -qx "$svc"; then ok "[PASS] $svc is running"; else warn "[FAIL] $svc is not running. Try: $ME start, then $ME logs $svc"; bad=1; fi
  done
  local free_kb; free_kb="$(df -Pk "$ROOT" | awk 'NR==2{print $4}')"
  if [ "${free_kb:-0}" -lt 2000000 ]; then warn "[FAIL] Under 2 GB free on this disk. Free space before the database fills it."; bad=1; else ok "[PASS] Disk space: $((free_kb / 1024 / 1024)) GB free"; fi
  local d; d="$(env_get DOMAIN)"
  if [ -n "$d" ]; then
    if curl -fsS -o /dev/null --max-time 10 "https://$d/ready" 2>/dev/null; then ok "[PASS] https://$d answers with a valid certificate"; else warn "[WARN] https://$d did not answer from this machine. Check that the address points here, ports 80 and 443 are open, and: $ME logs caddy"; fi
  fi
  d="$(env_get ANYWHERE)"
  if [ -n "$d" ]; then
    if curl -fsS -o /dev/null --max-time 10 "https://$d/ready" 2>/dev/null; then ok "[PASS] from anywhere: https://$d answers"; else warn "[WARN] from anywhere: https://$d did not answer. Is this machine online? Then: $ME logs anywhere"; fi
  fi
  local age; age="$(docker image inspect laris-app:current --format '{{.Created}}' 2>/dev/null | cut -c1-10 || true)"
  if [ -n "$age" ]; then
    local days=$(( ( $(date +%s) - $(date -d "$age" +%s 2>/dev/null || echo "$(date +%s)") ) / 86400 ))
    if [ "$days" -gt 90 ]; then warn "[WARN] The app image is $days days old. Apply security updates: $ME security"; else ok "[PASS] The app image is $days days old"; fi
  fi
  say ""
  say "${B}Inside LARIS${N}"
  if [ "$bundle" = 1 ]; then
    local stamp out; stamp="$(date +%Y%m%d-%H%M%S)"; out="$ROOT/laris-diagnostics-$stamp"
    dc exec -T app python scripts/doctor.py --bundle /tmp/laris-diagnostics.zip || bad=1
    dc cp app:/tmp/laris-diagnostics.zip "$out.zip" 2>/dev/null || warn "could not copy the bundle out of the container"
    # recent log lines with addresses, emails and long tokens removed
    dc logs --no-color --tail 300 app 2>&1 | sed -E 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]+/<email>/g; s/[A-Za-z0-9_-]{32,}/<token>/g; s/[0-9]{1,3}(\.[0-9]{1,3}){3}/<ip>/g' > "$out-log.txt"
    ok "Send these two files at https://larisniaga.com/#/report?app=enterprise : $out.zip and $out-log.txt (no passwords, keys or customer data are in them)."
  else
    dc exec -T app python scripts/doctor.py || bad=1
  fi
  [ "$bad" = 0 ] || exit 1
}

level_of() {  # level_of line before: sets LEVEL to DEBUG, INFO, WARNING or ERROR. LARIS, PostgreSQL and Caddy each write it their own way; a line without one belongs to the line before it
  local x="${1:0:90}" w=""
  if [[ "$x" =~ (^|[^A-Za-z])(DEBUG[0-9]?|INFO|INF|LOG|NOTICE|WARNING|WARN|WRN|ERROR|ERR|FATAL|FTL|PANIC|CRITICAL)([:[:space:]]|$) ]]; then w="${BASH_REMATCH[2]}"
  elif [[ "$x" =~ \"level\":\"([a-z]+)\" ]]; then w="${BASH_REMATCH[1]^^}"
  elif [[ "$x" == Traceback\ * ]]; then w=ERROR; fi
  case "$w" in "") LEVEL="$2" ;; DEBUG*) LEVEL=DEBUG ;; INF* | LOG | NOTICE) LEVEL=INFO ;; WARN* | WRN) LEVEL=WARNING ;; *) LEVEL=ERROR ;; esac
}
only_levels() {  # only_levels WARNING,ERROR: lets those lines of a log through
  local x part y; declare -A last=()
  while IFS= read -r x; do
    part="${x%%|*}"; y="${x#*|}"; level_of "${y# }" "${last[$part]:-INFO}"; last[$part]="$LEVEL"
    case ",$1," in *",$LEVEL,"*) printf '%s\n' "$x" ;; esac
  done
}
cmd_logs() {
  need_installed
  local part=app want="" l
  local f=(-f)
  while [ $# -gt 0 ]; do case "$1" in --level) want="${2:-}"; want="${want^^}"; want="${want// /}"; shift 2 ;; --no-follow) f=(); shift ;; *) part="$1"; shift ;; esac; done
  for l in ${want//,/ }; do case "$l" in DEBUG | INFO | WARNING | ERROR) ;; *) die "--level takes one or more of DEBUG, INFO, WARNING, ERROR, with commas between them" ;; esac; done
  if [ "$part" = all ]; then part=""; fi
  say "The log of ${part:-all parts}${want:+, only $want}. Ctrl+C ends it."
  if [ -z "$want" ]; then dc logs --tail 200 ${f[@]+"${f[@]}"} ${part:+"$part"}; else dc logs --no-color --tail 2000 ${f[@]+"${f[@]}"} ${part:+"$part"} | only_levels "$want"; fi
}
# Starting by itself: Docker starts LARIS with the computer and starts again what ends; scripts/healthy.py ends what hangs; and on a server with systemd a look every
# five minutes brings back what is gone altogether. .off = stopped by the owner, so it stays off.
WATCH=/etc/systemd/system/laris-watch
write_watch() {
  { has_systemd && [ "$(id -u)" = 0 ]; } || return 0
  if [ "$(systemctl is-enabled docker 2>/dev/null)" = disabled ]; then systemctl enable docker >/dev/null 2>&1 && ok "Docker now starts with this computer, and LARIS with it."; fi
  printf '[Unit]\nDescription=LARIS Enterprise: start again what is gone\nAfter=docker.service\n\n[Service]\nType=oneshot\nEnvironment=HOME=/root LARIS_YES=1\nExecStart=/bin/bash "%s/enterprise/laris.sh" watch\n' "$ROOT" > "$WATCH.service"
  printf '[Unit]\nDescription=LARIS Enterprise: look every five minutes\n\n[Timer]\nOnBootSec=3min\nOnUnitActiveSec=5min\n\n[Install]\nWantedBy=timers.target\n' > "$WATCH.timer"
  systemctl daemon-reload && systemctl enable --now laris-watch.timer >/dev/null 2>&1 || warn "The look every five minutes could not be switched on."
}
no_watch() { if [ -f "$WATCH.timer" ] && [ "$(id -u)" = 0 ]; then systemctl disable --now laris-watch.timer >/dev/null 2>&1 || true; rm -f "$WATCH.timer" "$WATCH.service"; systemctl daemon-reload || true; fi; }
busy() { ! command -v pgrep >/dev/null || pgrep -af 'enterprise/laris\.sh' 2>/dev/null | grep -vE 'laris\.sh( (menu|logs|watch|status|usage|doctor)( .*)?)?$' | grep -q .; }  # an update, a restore or the like is at work; without pgrep nobody can tell
cmd_watch() {
  if ! installed || [ -f .off ] || [ -f .setup ] || busy; then return 0; fi
  local on gone="" s; on="$(dc ps --status running --services 2>/dev/null)" || return 0
  for s in db app backup; do grep -qx "$s" <<< "$on" || gone="$gone $s"; done
  [ -n "$gone" ] || return 0
  dc up -d && printf '%s Not running, so it was started again:%s.\n' "$(date +%Y-%m-%dT%H:%M:%S)" "$gone" | tee -a .restarts
}
mended() {  # what LARIS mended by itself: how often Docker started a part again, and the last reason that was written down
  local n last; n="$(docker inspect -f '{{.RestartCount}}' $(dc ps -aq db app backup 2>/dev/null) 2>/dev/null | awk '{s+=$1} END {print s+0}')"
  last="$({ cat .restarts 2>/dev/null; dc exec -T app cat /tmp/laris-restarts 2>/dev/null; } | sort | tail -1)" || true
  [ "$n" = 0 ] && [ -z "$last" ] || say "Mended by itself: $n restart$([ "$n" = 1 ] || echo s) since the last update.${last:+ The last one written down: $last}"
}
cmd_startup() {
  need_installed
  case "${1:-}" in
    "") if has_systemd && [ "$(systemctl is-enabled docker 2>/dev/null)" = disabled ]; then warn "LARIS does not start with this computer, because Docker does not. Mend it: sudo $ME startup on"; else say "LARIS starts with this computer, before anybody signs in. What ends or hangs is started again."; fi
      if [ -f "$WATCH.timer" ]; then say "Every five minutes a look brings back what is gone altogether."; elif has_systemd; then say "Not on: the look every five minutes that brings back what is gone altogether. Turn it on: sudo $ME startup on"; fi
      if [ -f .off ]; then say "You stopped LARIS, so it stays off until: $ME start"; fi; mended ;;
    on) has_systemd || die "This computer has no systemd. Let its own way of starting programs start Docker; LARIS then starts with it."
      [ "$(id -u)" = 0 ] || die "This needs administrator rights: sudo $ME startup on"
      write_watch; ok "LARIS starts with this computer, and is looked after every five minutes." ;;
    *) die "usage: startup | startup on" ;;
  esac
}
cmd_start() { need_installed; rm -f .off; dc up -d; wait_ready 240 && ok "LARIS is running." || warn "Not ready yet: $ME doctor"; }
cmd_stop() { need_installed; touch .off; dc stop; ok "Stopped. Your data is kept. Start again with: $ME start"; }
cmd_restart() { need_installed; rm -f .off; dc up -d --force-recreate app; wait_ready 240 && ok "LARIS is running." || warn "Not ready yet: $ME doctor"; }

# ---------------------------------------------------------------- change
apply() { dc up -d >/dev/null; wait_ready 240 && ok "Applied." || warn "Applied, but LARIS is not answering yet: $ME doctor"; }  # restart what changed and wait until it answers
cmd_config() {
  need_installed
  case "${1:-list}" in
    list) awk -F= '/^[A-Z]/{ n=$1; v=substr($0, length(n)+2); gsub(/^\047|\047$/, "", v); print n " = " (n ~ /(KEY|PASSWORD|TOKEN|SECRET)/ ? "(set, hidden)" : v) }' "$ENVF" ;;
    get) [ -n "${2:-}" ] || die "usage: config get NAME"; if [[ "$2" =~ (KEY|PASSWORD|TOKEN|SECRET) ]]; then env_get "$2" | sed 's/./*/g'; else env_get "$2"; fi ;;
    set) [ $# -ge 3 ] || die "usage: config set NAME value"; env_set "$2" "$3"; ok "$2 saved."; apply ;;
    unset) [ -n "${2:-}" ] || die "usage: config unset NAME"; env_unset "$2"; ok "$2 removed."; apply ;;
    *) die "usage: config list | get NAME | set NAME value | unset NAME" ;;
  esac
}

cmd_domain() {
  need_installed
  [ -n "${1:-}" ] || die "usage: domain your.address.example   (or: domain --none to serve on this machine only)"
  [ -z "$(env_get ANYWHERE)" ] || die "People reach this server at $(public_url) now. Turn that off first: $ME anywhere off"
  if [ "$1" = "--none" ]; then
    env_unset DOMAIN; env_unset COMPOSE_PROFILES; env_set APP_PUBLIC_URL "http://127.0.0.1:5000"
    dc --profile tls stop caddy >/dev/null 2>&1 || true
  else
    [[ "$1" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]] || die "That web address is not valid: letters, digits, dots and hyphens, no https://."
    env_set DOMAIN "$1"; env_set COMPOSE_PROFILES tls; env_set APP_PUBLIC_URL "https://$1"
  fi
  dc up -d
  ok "Now served at $(public_url). For HTTPS the address must point at this machine and ports 80 and 443 must be open."
}

cmd_anywhere() {  # an address of ours that leads here through a tunnel this server opens itself
  need_installed
  local out
  case "${1:-}" in
    "") die "usage: anywhere NAME   (people then open https://NAME.<our address>), or: anywhere off" ;;
    off)
      if [ -n "$(env_get ANYWHERE)" ]; then
        dc --profile anywhere rm -sf anywhere >/dev/null 2>&1 || true  # first: a tunnel that is in use cannot be removed
        env_unset ANYWHERE; env_unset TUNNEL_TOKEN; env_unset COMPOSE_PROFILES; env_set APP_PUBLIC_URL "http://127.0.0.1:5000"
        apply
      fi
      out="$(dc exec -T app python scripts/anywhere.py back)" || die "Nobody can come in from outside any more, but the address is still kept for you. To give it back, do this again later. (${out#ERROR: })"
      ok "Off. LARIS is at http://127.0.0.1:5000 again, on this machine only." ;;
    *)
      [ -z "$(env_get DOMAIN)" ] || die "This server has its own address already, $(public_url). To use one of ours instead, first: $ME domain --none"
      out="$(dc exec -T app python scripts/anywhere.py take "$1" | tr -d '\r')" || true
      local host token; host="$(printf '%s\n' "$out" | tail -2 | head -1)"; token="$(printf '%s\n' "$out" | tail -1)"
      [[ "$out" != *ERROR:* && "$host" =~ ^[a-z0-9]([a-z0-9.-]*[a-z0-9])$ && -n "$token" ]] || die "${out#*ERROR: }"
      env_set ANYWHERE "$host"; env_set TUNNEL_TOKEN "$token"; env_set COMPOSE_PROFILES anywhere; env_set APP_PUBLIC_URL "https://$host"
      apply
      local i
      for i in $(seq 20); do
        if curl -fsS -o /dev/null --max-time 5 "https://$host/ready" 2>/dev/null; then ok "People can now open LARIS from anywhere at https://$host. It works while this server is on and online."; return; fi
        sleep 3
      done
      warn "The address is yours: https://$host. It does not answer yet; a new address can need a few minutes. If it stays like this: $ME logs anywhere" ;;
  esac
}

cmd_site() {  # the business's own home page, served at /site/ (src/homepage.py)
  need_installed
  case "${1:-} ${2:-}" in
    "on ")
      mkdir -p site
      if [ -z "$(ls -A site)" ]; then
        cp enterprise/site/* site/
        dc exec -T app python scripts/site.py > site/info.xml.new && mv site/info.xml.new site/info.xml || rm -f site/info.xml.new
      fi
      [ -f site/index.html ] || [ -f site/index.htm ] || [ -f site/index.php ] || die "There is no index.html or index.php in $ROOT/site, so there is no page to show."
      chmod -R a+rX site
      env_set SITE_FOLDER ./site; env_set SITE_DIR /site; apply
      ok "$(public_url) now opens with your own home page. Its files are in $ROOT/site: a change shows as soon as you save it. Everything in that folder can be opened by anyone." ;;
    "off ") env_unset SITE_DIR; env_unset SITE_FOLDER; apply; ok "LARIS opens with its sign-in page again. Your files are still in $ROOT/site." ;;
    "php on")
      say "Building LARIS with PHP. This takes a few minutes."
      env_set SITE_PHP php-cgi
      dc build app 2>&1 | tail -n 3 || { env_unset SITE_PHP; die "LARIS could not be built with PHP, so nothing was changed. Check the internet connection."; }
      apply; ok "Pages that end in .php now run." ;;
    "php off") env_unset SITE_PHP; apply; ok "Pages that end in .php are not shown any more." ;;
    " ") if [ -n "$(env_get SITE_DIR)" ]; then say "On: $ROOT/site, at $(public_url)/site/, $([ -n "$(env_get SITE_PHP)" ] && echo with || echo without) PHP"; else say "Off: LARIS opens with its sign-in page."; fi ;;
    *) die "usage: site on | site off | site php on | site php off" ;;
  esac
}

# Signing in with a LARIS account (src/api/installer.py on our website): the person allows it in the browser, and this file gets what it needs, once.
ACCOUNT=.env.account  # name=value lines, readable by you only, until the licence is in use; never in git nor in the images (.env.*)
signed() { [ ! -f "$ACCOUNT" ] || sed -n "s/^$1=//p" "$ACCOUNT" | head -1; }
ask_site() { curl -sS --max-time 20 -H 'Content-Type: application/json' -d "$3" "$1/api/cloud/signin$2?plain=1"; }
cmd_signin() {
  local base="" got url code device every end; base="${1:-$(env_get LARIS_CLOUD_URL)}"; base="${base:-https://larisniaga.com}"
  [[ "$base" =~ ^https://[A-Za-z0-9.-]+(:[0-9]+)?$|^http://(127\.0\.0\.1|localhost)(:[0-9]+)?$ ]] || die "The licence service address must start with https:// and have no path."
  said() { sed -n "s/^$1=//p" <<< "$got" | head -1; }
  got="$(ask_site "$base" "" "{\"computer\":\"$(uname -n | tr -cd 'A-Za-z0-9.-' | cut -c1-60)\",\"system\":\"Linux\"}")" || die "The LARIS website could not be reached. Is this computer online?"
  url="$(said url)"; code="$(said code)"; device="$(said device)"; every="$(said every)"; end=$((SECONDS + $(said seconds | tr -cd 0-9 | sed 's/^$/0/')))
  [ -n "$device" ] || die "The LARIS website cannot do this yet. Use the licence key from our email instead."
  [[ "$url" =~ ^https?://[A-Za-z0-9.:-]+/#/installer\?code=[A-Z]{4}-[A-Z]{4}$ ]] || die "The LARIS website gave an address that is not ours. Nothing was opened."
  say ""; say "Open this page on any computer or phone:"; say "  ${B}$url${N}"
  say "It shows the code ${B}$code${N}. Sign in or register there, then press Allow. Waiting..."
  if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && [ "$(id -u)" != 0 ] && command -v xdg-open >/dev/null; then xdg-open "$url" >/dev/null 2>&1 & fi
  while [ "$SECONDS" -lt "$end" ]; do
    sleep "${every:-3}"
    got="$(ask_site "$base" /answer "{\"device\":\"$device\"}" 2>/dev/null)" || continue
    case "$(said state)" in
      refused) die "You pressed No in the browser, so nothing was changed." ;;
      gone) break ;;
      done)
        ( umask 077; printf '%s\n' "$got" > "$ACCOUNT" )
        ok "Signed in as $(said name) ($(said email))."
        if [ -z "$(said key)" ]; then
          warn "No licence key found for $(said email). Ask us for one: https://larisniaga.com/#/enterprise/ask"
          if installed && [ ! -f .setup ]; then rm -f "$ACCOUNT"; fi
          return 0
        fi
        ok "Licence found: $(said plan), $(said seats) people$([ -z "$(said until)" ] || echo ", until $(said until)")."
        if installed && [ ! -f .setup ]; then cmd_licence "$(said key)"; fi
        return 0 ;;
    esac
  done
  die "Nobody pressed Allow in time. Run it again: $ME signin"
}

cmd_licence() {  # whose LARIS this is; another key, and with --owner another address for that owner
  need_installed
  local key="" owner="" out
  while [ $# -gt 0 ]; do case "$1" in --owner) owner="${2:-}"; shift 2 || die "--owner needs a name" ;; -*) die "usage: licence [KEY [--owner NAME]]" ;; *) key="$1"; shift ;; esac; done
  [ -n "$key" ] || [ -z "$owner" ] || key="$(signed key)"  # the key of the sign-in just now, and which owner gets its address
  if [ -z "$key" ]; then dc exec -T app python scripts/licence.py || die "Start LARIS first: $ME start"; say "Another licence or another account: $ME signin   or   $ME licence KEY"; return 0; fi
  [ -z "$(env_get ANYWHERE)" ] || die "The address $(env_get ANYWHERE) belongs to the licence in use now. First: $ME anywhere off. Then change the licence, and turn the address on again."
  out="$(LARIS_LICENCE_KEY="$key" dc exec -T -e LARIS_LICENCE_KEY app python scripts/licence.py use ${owner:+"$owner"} | tr -d '\r')" || die "${out#ERROR: }"
  [[ "$out" != ERROR:* ]] || die "${out#ERROR: }"
  rm -f "$ACCOUNT"
  # AI through LARIS Cloud signs in with the licence key; and LARIS remembers the licence for a minute
  if [[ "$(env_get ILMU_BASE_URL)" == */api/cloud/v1 ]]; then env_set ILMU_API_KEY "$key"; env_set RUNPOD_API_KEY "$key"; apply; else dc restart app >/dev/null; fi
  ok "$out"
}

cmd_chats() {  # the business's own Telegram bot and WhatsApp Business account: scripts/chats.py, inside the app container
  need_installed
  local -a a=("$@"); local s=0; [ -t 0 ] && [ "$YES" = 0 ] && s=1
  case " $* " in *" off "* | *" new "* | *" --help "* | *" -h "*) s=0 ;; esac
  if [ "$s" = 1 ] && [ "${1:-}" = whatsapp ] && [[ " $* " != *" --number "* ]]; then local n; read -r -p "The phone number ID (digits), from the WhatsApp page of your app at Meta: " n </dev/tty; a+=(--number "$n"); fi
  if [ "$s" = 1 ] && [ -n "${1:-}" ] && [ -z "${LARIS_VALUE:-}" ]; then
    case "$1" in telegram) read -r -s -p "The token @BotFather gave you (it stays hidden): " LARIS_VALUE </dev/tty; echo ;;
      whatsapp) read -r -s -p "The access token of your app at Meta (it stays hidden): " LARIS_VALUE </dev/tty; echo
        read -r -s -p "The app secret, from App settings, Basic (it stays hidden): " LARIS_VALUE2 </dev/tty; echo ;; esac
  fi
  export LARIS_VALUE="${LARIS_VALUE:-}" LARIS_VALUE2="${LARIS_VALUE2:-}"
  dc exec -T -e LARIS_VALUE -e LARIS_VALUE2 app python scripts/chats.py ${a[@]+"${a[@]}"}
}
cmd_devices() {  # which devices may sign in, when only approved ones may: scripts/devices.py, inside the app container
  need_installed
  dc exec -T app python scripts/devices.py "$@"
}
cmd_limits() {  # what LARIS may use of this computer, and whom it tells: scripts/limits.py, inside the app container. Docker keeps the limits, so what changed is started again
  need_installed
  local out rc=0 x new=''
  case " $* " in *" off "* | *" --help "* | *" -h "*) ;; " tell hook "*)
    if [ -z "${LARIS_VALUE:-}" ] && [ -t 0 ] && [ "$YES" = 0 ]; then read -r -s -p "The address of the channel, an incoming webhook (it stays hidden): " LARIS_VALUE </dev/tty; echo; fi ;; esac
  export LARIS_VALUE="${LARIS_VALUE:-}"
  out="$(dc exec -T -e LARIS_VALUE app python scripts/limits.py "$@" | tr -d '\r')" || rc=$?
  while IFS= read -r x; do
    case "$x" in 'SET '*) x="${x#SET }"; new=1; if [ -n "${x#*=}" ]; then env_set "${x%%=*}" "${x#*=}"; else env_unset "${x%%=*}"; fi ;; *) say "$x" ;; esac
  done <<< "$out"
  [ "$rc" = 0 ] || return "$rc"
  [ -z "$new" ] || apply
}

cmd_ai() {  # which AI services LARIS asks, for what, in which order: scripts/ai.py, inside the app container
  need_installed
  local out new rc=0 x ask=0; local -a a=()
  for x in "$@"; do if [ "$x" = --key ]; then ask=1; else a+=("$x"); fi; done
  if [ "${1:-}" = own ]; then [ -z "${2:-}" ] || export LARIS_VALUE="$2"; a=(own); fi
  case "${1:-}" in add | own) ask=1 ;; esac
  case " $* " in *" --help "* | *" -h "*) ask=0 ;; esac
  if [ "$ask" = 1 ] && [ -z "${LARIS_VALUE:-}" ] && [ -t 0 ] && [ "$YES" = 0 ]; then read -r -s -p "The key of this AI service (empty when it needs none): " LARIS_VALUE </dev/tty; echo; fi
  export LARIS_VALUE="${LARIS_VALUE:-}" AI_SERVICES_KEYS; AI_SERVICES_KEYS="$(env_get AI_SERVICES_KEYS)"
  out="$(dc exec -T -e AI_SERVICES_KEYS -e LARIS_VALUE app python scripts/ai.py ${a[@]+"${a[@]}"} | tr -d '\r')" || rc=$?
  unset AI_SERVICES_KEYS  # compose would take it instead of the new one
  new="$(sed -n 's/^SAVE=//p' <<< "$out")"
  sed '/^SAVE=/d' <<< "$out"
  [ "$rc" = 0 ] || return "$rc"
  if [ -n "$new" ]; then env_set AI_SERVICES_KEYS "$new"; apply; fi
}

cmd_offsite() {
  need_installed
  say "Encrypted backups to an S3-compatible bucket you own (Cloudflare R2, Backblaze B2, AWS S3, MinIO). Make the bucket private first."
  local ep bucket ak sk
  ep="$(ask "Endpoint (for example https://<account>.r2.cloudflarestorage.com)" "${OFFSITE_ENDPOINT:-}")"; [ -n "$ep" ] || die "An endpoint is needed."
  bucket="$(ask "Bucket name" "${OFFSITE_BUCKET:-}")"; [ -n "$bucket" ] || die "A bucket name is needed."
  ak="$(ask "Access key id" "${OFFSITE_KEY_ID:-}")"; [ -n "$ak" ] || die "An access key id is needed."
  if [ -t 0 ] && [ "$YES" = 0 ]; then read -r -s -p "Secret access key: " sk </dev/tty; echo; else sk="${OFFSITE_SECRET:-}"; fi
  [ -n "$sk" ] || die "A secret access key is needed."
  export OFFSITE_ENDPOINT="$ep" OFFSITE_BUCKET="$bucket" OFFSITE_KEY_ID="$ak" OFFSITE_SECRET="$sk"
  cmd_places add s3 "$@"
}

PLACES=backup-config/places.json
own_config() {  # Docker makes this folder itself, as root, when it is not there yet
  mkdir -p backup-config
  [ -O backup-config ] || BACKUP_CONFIG_MODE=rw dc run --rm --no-deps -T --entrypoint chown backup -R "$(id -u):$(id -g)" /config >/dev/null 2>&1 || die "The folder $ROOT/backup-config belongs to another user. Mend it: sudo chown -R $(id -un) $ROOT/backup-config"
  chmod 700 backup-config
}
free_folders() { local n; for n in 1 2 3; do grep -qs "\"/folder$n\"" "$PLACES" || env_unset "BACKUP_FOLDER$n"; done; }
cmd_aitools() {  # AI control: what an AI tool may do with this server: enterprise/aitools.py, on this server itself, because it runs these commands
  need_installed
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null || die "AI control needs Python 3.10 or newer on this server. For example: sudo apt install python3"
  exec python3 "$ROOT/enterprise/aitools.py" "$@"
}
cmd_places() {  # where copies go, when, with what in them, in which order: enterprise/backups.py, inside the backup container
  need_installed
  local had=0 rc=0 i n folder="" at; local -a a=("$@") e=()
  [ -s "$PLACES" ] && had=1
  case "${1:-}" in
    "" | --json | -h | --help) ;;
    *)
      own_config
      env_set LARIS_FOLDER .; env_set BACKUP_CONFIG_MODE rw
      if [ "${1:-} ${2:-}" = "add folder" ]; then
        for ((i = 2; i < ${#a[@]}; i++)); do [ "${a[i]}" != --path ] || { at=$((i + 1)); folder="${a[at]:-}"; }; done
        case "$folder" in "" | /*) ;; *) folder="$FROM/$folder" ;; esac
        [ -d "$folder" ] || die "Give the folder with --path; it has to exist already, best on another disk."
        folder="$(cd "$folder" && pwd)"; free_folders
        for n in 1 2 3; do i="$(env_get "BACKUP_FOLDER$n")"; [ -n "$i" ] && [ "$i" != "$folder" ] || break; [ "$n" != 3 ] || die "Copies already go to three folders. Remove one first."; done
        env_set "BACKUP_FOLDER$n" "$folder"; a[at]="/folder$n"; e=(-e "LARIS_PLACE_SHOWN=$folder")
      elif [ "${1:-} ${2:-}" = "add s3" ]; then
        [ -n "${OFFSITE_SECRET:-}" ] || { cmd_offsite "${@:3}"; return; }
        e=(-e OFFSITE_ENDPOINT -e OFFSITE_BUCKET -e OFFSITE_KEY_ID -e OFFSITE_SECRET)
      fi
      dc up -d backup >/dev/null ;;
  esac
  docker exec ${e[@]+"${e[@]}"} "$(dc ps -q backup)" python3 /backups.py ${a[@]+"${a[@]}"} || rc=$?
  if [ "${1:-}" = remove ]; then free_folders; fi
  if [ "$had" = 0 ] && [ -s "$PLACES" ]; then dc up -d --force-recreate backup >/dev/null; fi  # from now on it follows the list
  return "$rc"
}

cmd_reset_owner() {
  need_installed
  dc exec -T app python scripts/create_token.py list
  say "Give the user name (as listed) and the new sign-in name. You will be asked for the new password."
  local who name; who="$(ask "User" "")"; name="$(ask "Sign-in name" "owner")"
  [ -n "$who" ] || die "A user is needed."
  dc exec app python scripts/create_token.py account "$who" "$name" --reactivate
}

# ---------------------------------------------------------------- backup and restore
cmd_backup() {
  need_installed
  if [ -s "$PLACES" ]; then cmd_places run; return; fi
  dc exec -T backup bash /backup.sh /backups
  ok "Backup done: $(ls -t backups/*.sql.gz 2>/dev/null | head -1)"
}
cmd_restore() { need_installed; [ -n "${1:-}" ] || die "usage: restore backups/<dump>.sql.gz   (or --list)"; if [ -f "$1" ] && [ ! -r "$1" ]; then with_root "$ROOT/enterprise/laris.sh" restore "$1"; fi; bash scripts/restore.sh "$@"; }

# ---------------------------------------------------------------- update, security, rollback
code_files=(Dockerfile docker-compose.yml .dockerignore VERSION requirements.txt run.sh)
code_dirs=(src db scripts web config docs knowledge enterprise)  # replaced by an update; data, .env and backups are never touched
keep_previous() {  # keep_previous version dumpname: the code as it is now, for rollback
  rm -rf "$PREV"; mkdir -p "$PREV"
  local present=() d; for d in "${code_dirs[@]}" "${code_files[@]}"; do [ -e "$d" ] && present+=("$d"); done
  tar -czf "$PREV/source.tar.gz" "${present[@]}"
  echo "$1" > "$PREV/version"; echo "${2:-}" > "$PREV/dump"
  docker tag laris-app:current laris-app:previous 2>/dev/null || true
}

rollback_code() {
  [ -f "$PREV/source.tar.gz" ] || die "There is no previous version to go back to."
  say "Putting the previous version ($(cat "$PREV/version")) back..."
  local d; for d in "${code_dirs[@]}"; do rm -rf "${ROOT:?}/$d.old"; [ -e "$ROOT/$d" ] && mv "$ROOT/$d" "$ROOT/$d.old"; done  # moved away first, so files only the newer version had do not stay behind
  tar -xzf "$PREV/source.tar.gz" -C "$ROOT"
  for d in "${code_dirs[@]}"; do rm -rf "${ROOT:?}/$d.old"; done
  if docker image inspect laris-app:previous >/dev/null 2>&1; then docker tag laris-app:previous laris-app:current; dc up -d --no-build; else dc up -d --build; fi
}

fresh_dump() {  # a backup right now; prints the file name
  if [ -s "$PLACES" ]; then set -- python3 /backups.py local; else set -- bash /backup.sh /backups; fi
  dc exec -T backup "$@" >/dev/null || die "The backup before the change failed, so nothing was changed. Fix it ($ME logs backup) and try again."
  local f newest=""
  for f in backups/laris-*.sql.gz; do [ -e "$f" ] || continue; case "$f" in *before-restore*|*final*|*laris-from-*) ;; *) newest="$f" ;; esac; done  # names carry the time, so the last one is the newest
  [ -n "$newest" ] || die "The backup ran but no dump file was found in ./backups."
  echo "$newest"
}

copy_code() {  # copy_code from to: the program only. Moved away first, so files only the older version had do not stay behind
  local d
  for d in "${code_dirs[@]}"; do rm -rf "${2:?}/$d.old"; if [ -e "$2/$d" ]; then mv "$2/$d" "$2/$d.old"; fi; if [ -e "$1/$d" ]; then cp -R "$1/$d" "$2/$d"; fi; done
  if [ -f "$2/enterprise.old/license_public.key" ] && [ ! -f "$2/enterprise/license_public.key" ]; then cp -f "$2/enterprise.old/license_public.key" "$2/enterprise/"; fi  # a file of yours that is not in the release
  for d in "${code_files[@]}"; do if [ -f "$1/$d" ]; then cp -f "$1/$d" "$2/"; fi; done
  for d in "${code_dirs[@]}"; do rm -rf "${2:?}/$d.old"; done
}

put_version() {  # put_version folder: the unpacked, trusted release takes the place of the version that runs
  local old new dump; old="$(version)"; new="$(cat "$1/VERSION")"
  if command -v flock >/dev/null; then exec 9> "$ROOT/.lock"; flock -n 9 || die "Another command is updating LARIS at this moment. Wait until it is done."; fi
  say "Updating $old to $new. The data is backed up first and the old version is kept for rollback."
  dump="$(fresh_dump)"; ok "Backed up to $dump"
  keep_previous "$old" "$dump"
  copy_code "$1" "$ROOT"
  if dc build --pull app backup db 2>&1 | tail -n 3 && dc up -d && wait_ready 420; then
    write_timer; write_watch; ok "LARIS is now $new."; say "If something looks wrong: $ME rollback"
  else
    warn "The new version did not start. Going back to $old automatically."
    rollback_code; wait_ready 240 && ok "Back on $old. Your data was not changed." || warn "Still not ready: $ME doctor"
    exit 1
  fi
}

SITE=https://larisniaga.com UNIT=/etc/systemd/system/laris-update
update_at() { local t; t="$(env_get UPDATE_AT)"; if [[ "$t" =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]]; then echo "$t"; else echo 02:00; fi; }  # the owner's time, by the clock of this server
clock() { date '+%H:%M (UTC%:z)'; }
update_time() { local a n; a="$(update_at)"; n="$(date +%H:%M)"; [ $(((10#${n%:*} * 60 + 10#${n#*:} - 10#${a%:*} * 60 - 10#${a#*:} + 1440) % 1440)) -lt 180 ]; }  # for three hours from then on, so a look made up for in the daytime installs nothing
write_timer() {  # looks for a new version once a day; an offline installation never contacts anybody by itself
  { has_systemd && [ "$(id -u)" = 0 ]; } || return 0
  if [ -z "$(env_get LARIS_CLOUD_URL)" ]; then no_timer; return; fi
  printf '[Unit]\nDescription=LARIS Enterprise: look for a new version\nAfter=docker.service network-online.target\nWants=network-online.target\n\n[Service]\nType=oneshot\nEnvironment=HOME=/root LARIS_YES=1\nExecStart=/bin/bash "%s/enterprise/laris.sh" update --night\n' "$ROOT" > "$UNIT.service"
  printf '[Unit]\nDescription=LARIS Enterprise: look for a new version once a day\n\n[Timer]\nOnCalendar=*-*-* %s\nRandomizedDelaySec=20min\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n' "$(update_at)" > "$UNIT.timer"
  systemctl daemon-reload && systemctl enable --now laris-update.timer >/dev/null 2>&1 || warn "The daily look for a new version could not be switched on."
}
no_timer() { if [ -f "$UNIT.timer" ] && [ "$(id -u)" = 0 ]; then systemctl disable --now laris-update.timer >/dev/null 2>&1 || true; rm -f "$UNIT.timer" "$UNIT.service"; systemctl daemon-reload || true; fi; }
newer_noted() { local v; v="$(cut -d' ' -f1 "$ROOT/.update" 2>/dev/null)" || true; if [ -n "$v" ] && [ "$v" != "$(version)" ] && [ "$(newer "$(version)" "$v")" = "$v" ]; then echo "$v"; fi; }  # a newer version the last look found
tell_newer() { local v; v="$(newer_noted)"; if [ -n "$v" ]; then warn "Version $v is out. Get it with: $ME update"; fi; }

channel() { if [ "$(env_get CHANNEL)" = nightly ]; then echo nightly; else echo release; fi; }  # release: versions that were on nightly first

update_online() {  # update_online check|ask|night
  local base f got file; local -a o
  base="$(env_get LARIS_CLOUD_URL)"
  if [ "$1" = night ] && [ -z "$base" ]; then return 0; fi
  base="${base:-$SITE}"
  f="$(dc run --rm --no-deps -T app python scripts/release.py newest "$base" -linux.run "$(channel)" 2>/dev/null)" || die "No newer version could be looked up at $base. Is this computer online?"
  mapfile -t o <<<"$(tr -d '\r' <<<"$f")"  # version, name, size, SHA-256, signature
  printf '%s %s\n' "${o[0]}" "$(date +%F)" > "$ROOT/.update"
  if [ -z "$(newer_noted)" ]; then
    if [ "${o[0]}" = "$(version)" ]; then say "You run $(version), the newest version."
    else say "You run $(version). The newest $(channel) version is ${o[0]}, which is older: LARIS updates again when one is newer than yours."; fi
    return 0
  fi
  say "Version ${o[0]} is out ($((o[2] / 1000000)) MB). You run $(version)."
  case "$1" in
    check) return 0 ;;
    night) if [ "$(env_get AUTO_UPDATE)" != 1 ] || [ "$(cat "$ROOT/.update-tried" 2>/dev/null)" = "${o[0]}" ]; then return 0; fi
      update_time || return 0
      echo "${o[0]}" > "$ROOT/.update-tried" ;;  # a version that failed is not tried again by itself
  esac
  [ -n "${o[4]:-}" ] || die "It is not signed for updates over the internet yet. Get the file from $base/download/enterprise and run it."
  confirm "Download and install it? Your data is backed up first." || die "Cancelled, nothing changed."
  mkdir -p updates; file="updates/${o[1]}"
  for f in updates/*; do case "$f" in "$file" | "$file.part") ;; *) rm -f "$f" ;; esac; done
  if [ ! -f "$file" ]; then
    [ "$(stat -c %s "$file.part" 2>/dev/null)" = "${o[2]}" ] || curl -fL --progress-bar --retry 3 -C - --max-filesize "${o[2]}" -o "$file.part" "$base/download/enterprise/${o[1]}" || die "The download stopped before the end. Run this again: it goes on from there."
    got="$(sha256sum "$file.part" | cut -d' ' -f1)"
    if [ "$got" != "${o[3]}" ]; then rm -f "$file.part"; die "The download was damaged, so it was not used. Try again."; fi
    mv "$file.part" "$file"
  fi
  printf '%s\n' "${o[4]}" > "$file.sig"
  cmd_update "$file"
}

cmd_update() {
  need_installed
  local tar="" sig="" force=0 how=ask
  while [ $# -gt 0 ]; do case "$1" in
    --sig) sig="$2"; shift 2 ;; --force) force=1; shift ;; --yes) YES=1; shift ;;
    --check) how=check; shift ;; --night) how=night; shift ;;
    --auto)
      case "${2:-}" in
        on | [0-9]:[0-5][0-9] | [01][0-9]:[0-5][0-9] | 2[0-3]:[0-5][0-9])
          { has_systemd && [ "$(id -u)" = 0 ] && [ -n "$(env_get LARIS_CLOUD_URL)" ]; } || die "This works on a server with systemd that is not set up as offline. Run it with sudo."
          case "$2" in on) ;; ?:*) env_set UPDATE_AT "0$2" ;; *) env_set UPDATE_AT "$2" ;; esac
          write_timer; [ -f "$UNIT.timer" ] || die "The daily look for a new version could not be set up."
          env_set AUTO_UPDATE 1; ok "New versions are installed by themselves at $(update_at) or up to 20 minutes later, by the clock of this server: it is $(clock) here now. Your data is backed up first, and LARIS goes back if a version does not start." ;;
        off) env_unset AUTO_UPDATE; ok "New versions are installed only when you say so." ;;
        *) die "usage: update --auto on | off | a time such as 03:30 (24 hours, by the clock of this server)" ;;
      esac; return ;;
    *) tar="$1"; shift ;;
  esac; done
  if [ -z "$tar" ]; then update_online "$how"; return; fi
  [ -f "$tar" ] || die "There is no file $tar. Without a file, laris update gets the newest version itself."
  tar="$(cd "$(dirname "$tar")" && pwd)/$(basename "$tar")"
  [ -n "$sig" ] || sig="$tar.sig"
  [ -f "$sig" ] || die "The signature file $sig is missing. A release without its signature is never installed."
  preflight
  say "Checking the signature..."
  dc run --rm --no-deps -T -v "$tar:/rel/release.tar.gz:ro" -v "$sig:/rel/release.sig:ro" app python scripts/release.py verify /rel/release.tar.gz /rel/release.sig || die "Not installed: this file is not a genuine LARIS release."
  local new old skip; old="$(version)"
  skip="$(head -c 6000 "$tar" | LC_ALL=C sed -n 's/^SKIP=\([0-9][0-9]*\)$/\1/p' | head -1)"  # the one setup file: a script with the program packed behind it
  UNPACKED="$(mktemp -d)"; trap 'rm -rf "$UNPACKED"' EXIT
  tail -n +"${skip:-1}" "$tar" | tar -xz -C "$UNPACKED" --strip-components=1 --no-same-owner 2>/dev/null || die "The release could not be unpacked, so nothing was changed."
  new="$(head -1 "$UNPACKED/VERSION" 2>/dev/null | tr -d '\r\n' || true)"
  [[ "$new" =~ ^[0-9]+(\.[0-9]+){1,2}(\.(ALPHA|BETA|RC))?$ ]] || die "The release has no readable version."
  if [ "$force" = 0 ] && { [ "$old" = "$new" ] || [ "$(newer "$old" "$new")" != "$new" ]; }; then die "This is version $new and you run $old: not newer. Use --force to install it anyway."; fi
  put_version "$UNPACKED"
}

cmd_channel() {  # nothing is installed by choosing one
  need_installed
  case "${1:-}" in
    nightly) confirm "Nightly gets each new version at once, with faults that nobody has seen yet. Your data is backed up before every update. Change to Nightly?" || die "Cancelled, nothing changed."; env_set CHANNEL nightly; rm -f "$ROOT/.update" ;;
    release) env_unset CHANNEL; rm -f "$ROOT/.update" ;;
    "") ;;
    *) die "usage: channel [release | nightly]" ;;
  esac
  ok "This server gets $(channel) versions."
  update_online check
}

cmd_security() {
  need_installed
  preflight
  say "Security update: fresh base images and operating-system packages for LARIS, the database and HTTPS. Your data is backed up first."
  local dump; dump="$(fresh_dump)"; ok "Backed up to $dump"
  keep_previous "$(version)" "$dump"
  dc pull caddy 2>&1 | tail -n 2 || true
  if dc build --pull --no-cache app backup db 2>&1 | tail -n 3 && dc up -d && wait_ready 420; then
    ok "Updated. The code is the same version ($(version)); the system layers underneath are current."
    say "Host operating-system updates (apt, dnf) are yours to apply as usual."
  else
    warn "The refreshed images did not start. Going back to the previous ones."
    rollback_code; exit 1
  fi
}

# ---------------------------------------------------------------- the word `laris` in every terminal
PATH_TEXT="With it you can type laris status (or any other command) in every new terminal. Without it you would have to give the whole folder each time. It changes nothing else, only your account sees it, and laris path off takes it away."
write_command() { printf '#!/bin/sh\n# LARIS Enterprise\nexec %q "$@"\n' "$ROOT/enterprise/laris.sh" > "$1"; chmod 755 "$1"; }
cmd_path() {
  local f; f="$(path_file)"
  if [ -e "$f" ] && ! grep -qs 'LARIS Enterprise' "$f"; then die "$f is another program, so it was left alone."; fi
  case "${1:-}" in
    on) mkdir -p "$(dirname "$f")"; write_command "$f"
      case ":$PATH:" in *":$(dirname "$f"):"*) ok "Done. Type: laris status" ;; *) ok "Done: $f"; say "Your PATH does not have that folder yet. Sign in again, or add this line to ~/.profile:  export PATH=\"\$HOME/.local/bin:\$PATH\"" ;; esac ;;
    off) rm -f "$f"; ok "The laris command is gone. LARIS itself runs on." ;;
    "") if [ -e "$f" ]; then say "The laris command is on: $f"; else say "The laris command is off."; fi; say "$PATH_TEXT" ;;
    *) die "usage: path on | path off" ;;
  esac
}

cmd_repair() {  # everything that can be made again is made again; the data is in its own volume and folders
  need_installed
  preflight
  say "Repair: LARIS is built again from scratch and its containers are made new. Your data and settings are kept."
  dc build --no-cache app backup 2>&1 | tail -n 3 || die "LARIS could not be built, so nothing was changed. Check the internet connection."
  { dc up -d --force-recreate && wait_ready 420; } || die "LARIS does not answer after the repair: $ME logs app"
  local dump; dump="$(fresh_dump)"; ok "Backed up to $dump"
  dc exec -T db psql -q -U laris -d laris -c 'reindex database laris' || die "The database could not be refreshed: $ME logs db"
  ok "LARIS is repaired and running."
}

cmd_rollback() {
  need_installed
  [ -f "$PREV/source.tar.gz" ] || die "There is no previous version to roll back to."
  local with_data=0; [ "${1:-}" = "--with-data" ] && with_data=1
  say "This rolls LARIS back from $(version) to $(cat "$PREV/version")."
  confirm "Roll back?" || die "Cancelled, nothing changed."
  rollback_code
  if [ "$with_data" = 1 ]; then
    local dump; dump="$(cat "$PREV/dump")"
    [ -f "$dump" ] || die "The backup taken before the update ($dump) is missing."
    say "Putting the data back as it was before the update: $dump"
    echo restore | bash scripts/restore.sh "$dump"
  else
    say "The data was kept as it is now. If the new version changed it and the old one cannot read it: $ME rollback --with-data"
  fi
  wait_ready 240 && ok "LARIS is running version $(version)." || warn "Not ready yet: $ME doctor"
}

# ---------------------------------------------------------------- uninstall
cmd_uninstall() {
  need_installed
  local keep=0 purge=0
  while [ $# -gt 0 ]; do case "$1" in
    --keep-data) keep=1; shift ;; --purge) purge=1; shift ;; --yes) YES=1; shift ;; --confirm) CONFIRM="$2"; shift 2 ;;
    *) die "unknown option for uninstall: $1" ;;
  esac; done
  if [ "$keep" = 1 ] && [ "$purge" = 1 ]; then die "Use --keep-data or --purge, not both: --purge deletes the settings and backups the data needs."; fi
  say "${B}Uninstall LARIS${N}"
  if [ "$keep" = 1 ]; then say "Stops and removes LARIS and its images. The database, the backups and the settings stay, so a new install can pick them up."
  else say "Stops and removes LARIS, its images AND its database. A last backup is saved first in your home folder."; fi
  [ "$purge" = 1 ] && say "--purge also deletes this folder."
  typed uninstall "This cannot be undone." || die "Cancelled, nothing changed."
  local final=""
  if [ "$keep" = 0 ]; then
    final="$HOME/laris-final-backup-$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$final"; chmod 700 "$final"
    dc up -d --wait db >/dev/null 2>&1 || die "The database could not be started for the final backup, so nothing was removed. Look at: $ME logs db"
    ( umask 077; dc exec -T db pg_dump -U laris --no-owner --no-privileges laris | gzip > "$final/laris.sql.gz" ) || die "The final backup failed, so nothing was removed."
    [ -s "$final/laris.sql.gz" ] || die "The final backup is empty, so nothing was removed."
    ( umask 077; cp .env "$final/env"; [ -d backup-config ] && cp -r backup-config "$final/" ) || true
    if [ -d site ]; then cp -r site "$final/"; fi
    ok "Final backup (database, settings and backup key): $final  (it holds secrets: keep it private)"
  fi
  no_timer; no_watch
  if [ "$keep" = 1 ]; then dc --profile tls down --remove-orphans; else dc --profile tls down --remove-orphans -v; fi
  docker image rm laris-app:current laris-app:previous laris-backup:local laris-db:local >/dev/null 2>&1 || true
  if [ "$keep" = 1 ]; then ok "LARIS is removed and your data is kept. To use it again: $ME start"; return 0; fi
  rm -f "$ENVF"  # a later install starts clean; the last backup holds a copy
  if grep -qs "$ROOT/enterprise/laris.sh" "$(path_file)"; then rm -f "$(path_file)"; fi
  if [ "$purge" = 1 ]; then
    cd "$HOME"; rm -rf "${ROOT:?}"
    ok "LARIS and this folder are removed."
  else
    ok "LARIS is removed. This folder is left as it is; delete it yourself when you no longer need it."
  fi
  [ -z "$final" ] || say "To restore later: install again, then $ME restore $final/laris.sql.gz  (older daily dumps in ./backups stay in this folder unless you purge it)."
}

# ---------------------------------------------------------------- the menu: `laris` and nothing else
MENU=(  # group | what it says | command
  "Look|Status: does it run, licence, people, backups|status"
  "|Health check: what is wrong and how to mend it|doctor"
  "|Usage: what takes the space, and the backup places|usage"
  "|Limits: what LARIS may use, and whom it tells|limits"
  "|Log: what LARIS wrote down|logs"
  "Your data|Back up now|backup"
  "|Put a backup back|restore"
  "|Backup places: where copies go, and how it went|places"
  "|Add storage you own as a backup place|offsite"
  "Versions|Update LARIS|update"
  "Versions|Choose which versions this server gets|channel"
  "|Refresh the system parts under LARIS|security"
  "|Go back to the version before|rollback"
  "Settings|Sign in with your LARIS account: finds your licence|signin"
  "|Licence: whose LARIS this is, and another key|licence"
  "|Web address|domain"
  "|Reach LARIS from anywhere|anywhere"
  "|A home page of your own|site"
  "|AI|ai"
  "|Telegram and WhatsApp|chats"
  "|AI control: what an AI tool may do here|aitools"
  "|New password for somebody|reset-owner"
  "|Devices that may sign in|devices"
  "Run|Start|start"
  "|Stop|stop"
  "|Start again|restart"
  "Mend|Repair|repair"
  "|Move to another folder|move"
  "|Uninstall|uninstall"
)
pick() {  # pick "question" choice... -> the chosen one; fails when nothing was chosen
  local q="$1" i=0 a x; shift
  for x in "$@"; do i=$((i + 1)); printf '  %2d  %s\n' "$i" "$x" >&2; done
  read -r -p "$q (1 to $i, empty to go back): " a </dev/tty || return 1
  [[ "$a" =~ ^[0-9]{1,2}$ ]] && [ "$((10#$a))" -ge 1 ] && [ "$((10#$a))" -le "$i" ] || return 1
  shift "$((10#$a - 1))"; printf '%s\n' "$1"
}
menu_args() {  # menu_args command: asks for what the command needs, one argument on a line; fails when the person changed their mind
  local a; local -a all
  case "$1" in
    logs) a="$(pick "Which lines?" "Everything" "Warnings and errors" "Only errors")" || return 1
      case "$a" in Warn*) printf '%s\n' --level WARNING,ERROR ;; Only*) printf '%s\n' --level ERROR ;; esac ;;
    restore) mapfile -t all < <(ls -t backups/*.sql.gz 2>/dev/null | head -9); [ "${#all[@]}" -gt 0 ] || { warn "There is no backup in $ROOT/backups yet."; return 1; }
      pick "Which backup?" "${all[@]}" || return 1 ;;
    update) a="$(pick "Update LARIS" "Look for a newer version and install it" "Use a file I downloaded" "Install new versions by themselves, at a time I choose" "Install only when I say so")" || return 1
      case "$a" in
        Look*) ;; *choose) read -r -p "At what time? 24 hours, for example 03:30. It is $(clock) on this server (empty for $(update_at)): " a </dev/tty; printf -- '--auto\n%s\n' "${a:-$(update_at)}" ;; *so) printf -- '--auto\noff\n' ;;
        *) read -r -e -p "The file, with its folder (empty to go back): " a </dev/tty; [ -n "$a" ] || return 1; printf '%s\n' "${a/#\~/$HOME}" ;;
      esac ;;
    channel) a="$(pick "Which versions? Now: $(channel)" "Release: they were on Nightly first and held up" "Nightly: each new version at once")" || return 1
      case "$a" in Rel*) echo release ;; *) echo nightly ;; esac ;;
    licence) cmd_licence >&2 || true; read -r -p "Another licence key (empty to go back): " a </dev/tty; [ -n "$a" ] || return 1; printf '%s\n' "$a" ;;
    domain) read -r -p "Web address, for example laris.yourcompany.com, or none for this computer only (empty to go back): " a </dev/tty; [ -n "$a" ] || return 1; printf '%s\n' "${a/#none/--none}" ;;
    anywhere) read -r -p "The name you want in our address, for example kedai-ali, or off (empty to go back): " a </dev/tty; [ -n "$a" ] || return 1; printf '%s\n' "$a" ;;
    site) a="$(pick "Your home page" "Show it" "Do not show it" "Let it use PHP" "No PHP")" || return 1
      case "$a" in Show*) printf 'on\n' ;; Do*) printf 'off\n' ;; Let*) printf 'php\non\n' ;; *) printf 'php\noff\n' ;; esac ;;
    chats) a="$(pick "Telegram and WhatsApp" "See what is connected" "Create a Telegram bot with the LARIS bot" "Connect a Telegram bot with its token" "Connect WhatsApp Business" "Disconnect the Telegram bot" "Disconnect WhatsApp")" || return 1
      case "$a" in Create*) printf 'telegram\nnew\n' ;; Connect*Tele*) echo telegram ;; Connect*) echo whatsapp ;; *bot) printf 'telegram\noff\n' ;; Disc*) printf 'whatsapp\noff\n' ;; esac ;;
    devices) a="$(pick "Devices that may sign in" "See the list" "Approve a device" "Refuse a device" "Remove a device" "Let any device sign in")" || return 1
      case "$a" in See*) ;; Let*) echo off ;; *) cmd_devices >&2 || true; local w="${a%% *}"; read -r -p "Its code, from the list (empty to go back): " a </dev/tty; [ -n "$a" ] || return 1; printf '%s\n%s\n' "${w,,}" "$a" ;; esac ;;
    limits) a="$(pick "Limits and alerts" "See them" "Change a limit" "Tell me on Telegram" "Tell me by email" "Send a test")" || return 1
      case "$a" in Change*) a="$(pick "Which limit?" "Processor cores" "Memory in GB" "Storage in GB")" || return 1
          local n; read -r -p "$a, or 0 for no limit (empty to go back): " n </dev/tty; [ -n "$n" ] || return 1
          case "$a" in Pro*) echo --cores ;; Mem*) echo --memory ;; *) echo --disk ;; esac; printf '%s\n' "$n" ;;
        *Telegram) printf 'tell\ntelegram\n' ;; *email) read -r -p "Email address: " a </dev/tty; [ -n "$a" ] || return 1; printf 'tell\nemail\n--to\n%s\n' "$a" ;; Send*) echo test ;; esac ;;
    ai) a="$(pick "AI" "See the list" "Ask LARIS Cloud first, counted in your plan" "Ask ILMU first, with my own key" "Add another service, or AI on this computer")" || return 1
      case "$a" in See*) ;; Ask\ LARIS*) echo cloud ;; Add*)
          local u m; read -r -p "A name for it, like My Ollama: " a </dev/tty; [ -n "$a" ] || return 1
          read -r -p "Its address, like http://localhost:11434/v1: " u </dev/tty; [ -n "$u" ] || return 1
          read -r -p "The model for messages (empty: not for messages): " m </dev/tty
          printf 'add\n%s\n--url\n%s\n--text\n%s\n' "$a" "$u" "${m:--}" ;;
        *) read -r -s -p "The key (it stays hidden): " a </dev/tty; echo >&2; [ -n "$a" ] || return 1; printf 'own\n%s\n' "$a" ;; esac ;;
    move) read -r -p "The new folder, starting with / (empty to go back): " a </dev/tty; [ -n "$a" ] || return 1; printf '%s\n' "$a" ;;
    uninstall) a="$(pick "What about the data?" "Keep it, to use LARIS again later" "Remove it too, after a last backup")" || return 1
      case "$a" in Keep*) echo --keep-data ;; esac ;;
  esac
}
cmd_menu() {
  local i a row group text cmd args; local -a list
  trap ':' INT  # Ctrl+C ends the log, not the menu
  while installed && [ ! -f "$ROOT/.moved" ]; do
    clear 2>/dev/null || true
    say "${B}LARIS Enterprise $(version)${N}"
    if curl -fsS -o /dev/null --max-time 3 http://127.0.0.1:5000/ready 2>/dev/null; then ok "Running at $(public_url)"; else warn "LARIS does not answer. Start with the health check."; fi
    tell_newer
    i=0
    for row in "${MENU[@]}"; do i=$((i + 1)); IFS='|' read -r group text cmd <<<"$row"; printf '%s%-10s%s %2d  %s\n' "$B" "$group" "$N" "$i" "$text"; done
    a=""; read -r -p "Number (empty to leave): " a </dev/tty || true
    [ -n "$a" ] || break
    if [[ "$a" =~ ^[0-9]{1,2}$ ]] && [ "$((10#$a))" -ge 1 ] && [ "$((10#$a))" -le "$i" ]; then
      cmd="${MENU[$((10#$a - 1))]##*|}"; echo
      if args="$(menu_args "$cmd")"; then list=(); if [ -n "$args" ]; then mapfile -t list <<<"$args"; fi; bash "$ROOT/enterprise/laris.sh" "$cmd" ${list[@]+"${list[@]}"} || true; else continue; fi
    else warn "Choose a number from 1 to $i."; fi
    echo; read -r -p "Enter for the menu " a </dev/tty || true
  done
}

cmd_help() {
  cat <<EOF
${B}LARIS Enterprise $(version)${N}   $ME <command>      or $ME alone, for a menu

 Set up
   install       set LARIS up: [--domain D | --no-tls] [--public-key K | --public-key-file F] [--offline] [--business N --owner-name N --owner-user U --owner-email E] [--yes]
   path on|off   make laris a command in every terminal
   move FOLDER   move LARIS with its settings and backups to another folder
 Look
   status        say whether LARIS is running, which version and at which address
   usage         what takes the space on this computer and in the database, and how every backup place is doing
   limits        what LARIS may use of this computer: limits --cores 2 --memory 4 --disk 50 --at 80 (GB and percent; 0 takes a limit away).
                 limits tell telegram, tell whatsapp --number N, tell email --to ADDRESS, tell hook (Slack, Discord and others), off after any
                 of them stops it; limits test
   doctor        check everything, name what is wrong and how to fix it; --bundle makes two files for support
   logs [part]   follow the log of app, db, backup, caddy, anywhere or all; --level WARNING,ERROR shows only those lines
 Run
   start         start LARIS
   stop          stop LARIS until you start it again; your data stays
   restart       stop and start again
   startup       whether LARIS starts with this computer and what was started again; startup on turns it on (with sudo)
 Change
   signin        sign in with your LARIS account in a browser: finds your licence key and puts it in
   licence KEY   put in another licence key; --owner NAME also gives that owner the address it was issued to. Without KEY: whose LARIS this is
   config        show or change a setting: list, get NAME, set NAME value, unset NAME
   domain NAME   set the web address people use, with HTTPS; --none serves this computer only
   anywhere NAME let people reach this server from anywhere at an address of ours; anywhere off ends it
   site on|off   open LARIS with a home page of your own, from the folder site; site php on lets it use PHP
   ai            the AI services LARIS asks, in your order; the next one when one fails or its limit is reached.
                 ai cloud, ai own KEY (ILMU), ai add NAME --url ADDRESS --text MODEL --photo MODEL --voice MODEL --limit CALLS --warn CALLS,
                 ai change NAME (the same, or --move up, --off, --on, --key), ai remove NAME, ai test NAME, ai models ADDRESS
   chats         your own Telegram bot and WhatsApp Business account: chats shows them; chats telegram new lets the LARIS bot make one;
                 chats telegram, chats whatsapp --number ID, and off after either one takes it away (--bot NAME when you have several, up to 10)
   aitools       AI control, what an AI tool may do with this server: on, off, add NAME --may look|care|full, change NAME, remove NAME, yes NUMBER, no NUMBER, log;
                 aitools change --help says more
   reset-owner   give someone a new password when they cannot sign in
   devices       the devices that may sign in, when only approved ones may: devices approve CODE, refuse CODE, remove CODE;
                 devices off lets any device in
 Data
   backup        send a copy to every backup place now, on top of the planned ones
   places        where copies go, and how it went. places add folder NAME --path FOLDER, places add s3 NAME, places add cloud (1 GB free), places change NAME --at 03:00,15:30 --days mon,fri
                 --what files,settings,site --keep 90 --move up, places remove NAME, places test NAME, places get NAME; places add --help says more
   restore FILE  replace all data with a backup (the data of now is saved first)
   offsite       add storage you own as a backup place; asks for its address and keys (the same as places add s3)
 Versions
   update        get the newest version over the internet and install it: checks our signature, backs up first, undoes itself if it does not start
                 --check only looks; --auto 03:30 installs new versions by itself at that time, by this server's clock, --auto off does not (that is how it starts); update FILE takes a file you have
   channel       which versions this server gets: channel release (how it starts), or channel nightly for each new version at once
   security      refresh the system parts under LARIS; do it about once a month
   rollback      roll back to the version from before the last update; --with-data puts the data back too
 Mend or remove
   repair        build LARIS again and make its containers new; your data stays
   uninstall     remove LARIS and its database, after a last backup; --keep-data keeps the data, --purge deletes the folder too
EOF
}

# ---------------------------------------------------------------- main
main() {
  if [ "${1:-}" = update ] || [ "${1:-}" = restore ]; then
    local x; local -a given=("$1")
    for x in "${@:2}"; do case "$x" in /* | -*) ;; *) if [ -f "$FROM/$x" ]; then x="$FROM/$x"; fi ;; esac; given+=("$x"); done
    set -- "${given[@]}"
  fi
  if [ -f "$ROOT/.moved" ] && [ -f "$(cat "$ROOT/.moved")/enterprise/laris.sh" ]; then exec bash "$(cat "$ROOT/.moved")/enterprise/laris.sh" "$@"; fi
  if [ "${1:-}" = mcp ] && [ ! -r "$ENVF" ]; then die "AI control has to be started as root: $ME aitools says how."; fi
  if [ -e "$ENVF" ] && [ ! -r "$ENVF" ]; then with_root "$ROOT/enterprise/laris.sh" "$@"; fi
  if [ "$(env_get LARIS_CLOUD_URL)" = https://laris.larmkx.com ]; then env_set LARIS_CLOUD_URL "$SITE"; fi  # set up before we moved: the same service, at its new address
  local c="${1:-}"; shift || true
  if [ -z "$c" ]; then if installed && [ -t 0 ] && [ -t 1 ]; then c=menu; else c=help; fi; fi
  case "$c" in
    menu) cmd_menu ;; setup) cmd_setup "$@" ;; install) cmd_install "$@" ;; move) cmd_move "$@" ;; status) cmd_status ;; doctor) cmd_doctor "$@" ;; usage) cmd_usage "$@" ;; limits) cmd_limits "$@" ;; logs) cmd_logs "$@" ;;
    start) cmd_start ;; stop) cmd_stop ;; restart) cmd_restart ;; startup) cmd_startup "$@" ;; watch) cmd_watch ;;
    signin) cmd_signin "$@" ;; licence) cmd_licence "$@" ;; config) cmd_config "$@" ;; domain) cmd_domain "$@" ;; anywhere) cmd_anywhere "$@" ;; site) cmd_site "$@" ;; ai) cmd_ai "$@" ;; chats) cmd_chats "$@" ;; aitools) cmd_aitools aitools "$@" ;; mcp) cmd_aitools mcp "$@" ;; devices) cmd_devices "$@" ;; offsite) cmd_offsite "$@" ;; places) cmd_places "$@" ;; reset-owner) cmd_reset_owner ;;
    update) cmd_update "$@" ;; channel) cmd_channel "$@" ;; security) cmd_security ;; rollback) cmd_rollback "$@" ;; repair) cmd_repair ;; path) cmd_path "$@" ;;
    backup) cmd_backup ;; restore) cmd_restore "$@" ;;
    uninstall) cmd_uninstall "$@" ;; version) version ;; help | -h | --help) cmd_help ;;
    *) warn "There is no command \"$c\". $ME help lists them all."; exit 2 ;;
  esac
}
[ "${LARIS_SH_SOURCE_ONLY:-}" = 1 ] || main "$@"
