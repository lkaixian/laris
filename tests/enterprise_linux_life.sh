#!/usr/bin/env bash
# The life of LARIS Enterprise on a Linux server as a customer has it: only the one file, sudo, and the word `laris` (.github/workflows/enterprise.yml).
#   tests/enterprise_linux_life.sh <setup.run> <newer signed.run> <licence.txt>
set -euo pipefail
RUN="$(realpath "$1")" NEW="$(realpath "$2")" KEY="$(realpath "$3")" T="$(mktemp -d)" URL=http://127.0.0.1:5000 DIR=/opt/laris
export LARIS_YES=1
cd /  # nothing here may depend on the folder it is started from
part() { printf '\n== %s\n' "$*"; }
must() { local what="$1"; shift; if "$@"; then echo "ok  $what"; else echo "WRONG: $what"; exit 1; fi; }
refused() { local what="$1"; shift; if "$@" > "$T/out" 2>&1; then sed -E 's/(password )[^ ]+/\1<hidden>/' "$T/out"; echo "WRONG: $what was accepted"; exit 1; fi; echo "ok  $what is refused: $(tail -1 "$T/out")"; }
version() { sudo cat "$DIR/VERSION"; }
is() { [ "$(version)" = "$1" ]; }
signin() { curl -fsS "$URL/api/login" -H 'Content-Type: application/json' -d "{\"username\":\"ciowner\",\"password\":\"$(cat "$T/pw")\"}" | python3 -c 'import sys,json; print(json.load(sys.stdin)["token"])'; }
OLD="$(bash "$RUN" --check | sed 's/.*Enterprise \(.*\)\.$/\1/')" NEWER="$(bash "$NEW" --check | sed 's/.*Enterprise \(.*\)\.$/\1/')"

part "the file"
head -c -100 "$RUN" > "$T/cut.run"; refused "half a download" sudo bash "$T/cut.run"
must "nothing was written" test ! -e "$DIR"

ANSWERS=(--yes --no-tls --offline --business "CI Shop" --owner-name Owner --owner-user ciowner --owner-email owner@ci.example.test)
case "${DOCKER_CASE:-}" in
  missing | nocompose)
    part "a computer where Docker is ${DOCKER_CASE/nocompose/there without Compose}"
    dpkg --get-selections | awk '/^(docker|containerd|moby|runc)/{print $1}' | xargs sudo apt-get -qq purge -y > /dev/null
    if [ "$DOCKER_CASE" = missing ]; then sudo sh -c 'rm -f $(grep -rl download.docker.com /etc/apt/sources.list.d)'; must "Docker is gone" sh -c '! command -v docker'
    else sudo apt-get -qq install -y docker.io > /dev/null; sudo docker run -d --name neighbour --restart unless-stopped alpine:3 sleep 86400
      sudo sh -c 'rm -f /usr/local/lib/docker/cli-plugins/docker-compose /usr/local/libexec/docker/cli-plugins/docker-compose /usr/lib/docker/cli-plugins/docker-compose /usr/libexec/docker/cli-plugins/docker-compose'  # GitHub adds its own copy
      must "Compose is gone" sh -c '! sudo docker compose version > /dev/null 2>&1'; fi
    refused "installing Docker without being asked" sudo bash "$RUN" "${ANSWERS[@]}"
    must "still nothing written" test ! -e "$DIR"
    ANSWERS+=(--install-docker) ;;
esac

part "setup"
sudo bash "$RUN" "${ANSWERS[@]}" > "$T/setup" || { sed -E 's/(password )[^ ]+/\1<hidden>/' "$T/setup"; exit 1; }
sed -n 's/.*password \([^ ]*\).*/\1/p' "$T/setup" | head -1 > "$T/pw"; sed -E 's/(password )[^ ]+/\1<hidden>/' "$T/setup" | tail -14
if [ "${DOCKER_CASE:-}" = nocompose ]; then must "the other program on this Docker runs again" test "$(sudo docker inspect -f '{{.State.Running}}' neighbour)" = true; fi
must "settings are for the administrator only" test "$(sudo stat -c '%a %U' $DIR/.env)" = "600 root"
must "no sign of a half setup" sudo test ! -e $DIR/.setup
must "the laris command, for everybody with sudo" test -x /usr/local/bin/laris
laris status
TOK="$(signin)"; echo "::add-mask::$TOK"
curl -fsS "$URL/api/license" -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' -d "{\"key\":\"$(cat "$KEY")\"}" | python3 -c 'import sys,json; assert json.load(sys.stdin)["status"] == "active"'
echo "ok  the key built into the file accepts a licence"
laris doctor

part "the menu and the log"
printf '1\n\n\n' | timeout 60 script -qec laris "$T/menu" > /dev/null || true  # in a real terminal: Status, Enter for the menu, Enter to leave
sed 's/\x1b\[[0-9;?]*[A-Za-z]//g' "$T/menu"  # for the pictures of the guide
must "the menu opens and shows the status" sh -c "grep -q 'Health check: what is wrong' '$T/menu' && grep -q 'The app answers' '$T/menu'"
sudo timeout 8 laris logs --level INFO > "$T/log" || true
sudo timeout 8 laris logs all --level ERROR > "$T/errors" || true
must "the log shows the lines asked for" test "$(wc -l < "$T/log")" -gt 2
if grep ' INFO' "$T/errors"; then echo "WRONG: asked for errors, got more"; exit 1; fi

part "after a power cut"
sudo systemctl restart docker
for _ in $(seq 60); do if curl -fsS -o /dev/null "$URL/ready" 2>/dev/null; then break; fi; sleep 2; done
must "LARIS came back by itself" curl -fsS -o /dev/null "$URL/ready"
sleep 8; laris status > "$T/status" 2>&1; must "no false alarm about the backup" sh -c "! grep 'backup run failed' '$T/status'"

part "update"
cp "$NEW" "$T/bad.run"; cp "$NEW.sig" "$T/bad.run.sig"; echo x >> "$T/bad.run"
refused "a changed update" sh -c "cd '$T' && laris update bad.run"
must "for its signature, not its folder" grep -q "not a genuine LARIS release" "$T/out"
must "still $OLD" is "$OLD"
mkdir -p "$T/web/download/enterprise"; cp "$NEW" "$T/web/download/enterprise/"  # a stand-in for our download page, reached from inside Docker too
python3 - "$NEW" "$NEWER" > "$T/web/download/enterprise/latest.json" <<'PY'
import hashlib, json, os, sys
data = open(sys.argv[1], "rb").read()
print(json.dumps({"version": sys.argv[2], "files": [{"name": os.path.basename(sys.argv[1]), "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "sig": json.load(open(sys.argv[1] + ".sig"))}]}))
PY
GATE="$(sudo docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}')"
python3 -m http.server 8099 --bind "$GATE" --directory "$T/web" > "$T/web.log" 2>&1 & WEB=$!
must "an offline server has no timer" test ! -e /etc/systemd/system/laris-update.timer
refused "installing by itself on an offline server" laris update --auto on
laris config set LARIS_CLOUD_URL "http://$GATE:8099"
laris update --auto 3:30; must "the timer is on" systemctl is-enabled --quiet laris-update.timer; must "at the time the owner chose" grep -q "OnCalendar=.* 03:30$" /etc/systemd/system/laris-update.timer; laris update --auto off
sudo systemctl start laris-update.service || { sudo journalctl -u laris-update --no-pager | tail -20; exit 1; }
must "the nightly look installed nothing" is "$OLD"
laris status 2>&1 | tee "$T/status"; must "but the owner hears about it" grep -q "Version $NEWER is out" "$T/status"
laris update
must "now $NEWER, over the internet" is "$NEWER"
kill "$WEB"; laris config unset LARIS_CLOUD_URL
refused "the older file" sudo bash "$RUN"
must "the people are still there" test -n "$(signin)"
laris rollback
must "back on $OLD" is "$OLD"
sudo bash "$NEW" --yes  # the way without commands: open the newer file
must "$NEWER again, by opening the file" is "$NEWER"

part "repair and move"
laris repair
laris move /srv/laris
DIR=/srv/laris
must "the people came along" test -n "$(signin)"
must "the word laris follows" grep -q /srv/laris/ /usr/local/bin/laris

part "uninstall"
laris uninstall --confirm uninstall
must "no database is left" test -z "$(sudo docker volume ls -q | grep laris_db)"
must "a last backup is" sudo sh -c 'test -s /root/laris-final-backup-*/laris.sql.gz'
must "and no laris command" test ! -e /usr/local/bin/laris
echo; echo "ALL GOOD"
