#!/bin/bash
# Closes the server's own doors: SSH takes keys only and is reachable through Tailscale only; everything else from outside is refused.
#   sudo bash secure.sh        (this file; docs/deploy.md) does it, and takes it all back by itself after 5 minutes unless you run:
#   sudo bash secure.sh keep   (from a NEW connection: that proves you can still get in)
#   sudo bash secure.sh undo   takes it back now
set -eu
me="$(readlink -f "$0")"; conf=/etc/ssh/sshd_config.d/00-laris.conf; was=/root/.laris-ufw-before
[ "$(id -u)" = 0 ] || { echo "Run it with sudo."; exit 1; }
timer() { systemctl stop laris-undo.timer >/dev/null 2>&1 || true; systemctl reset-failed laris-undo.service >/dev/null 2>&1 || true; }
ssh_again() { sshd -t && systemctl try-reload-or-restart ssh; }
undo() { rm -f "$conf"; ssh_again || true; ufw --force disable >/dev/null; if [ -d "$was" ]; then cp -a "$was/." /etc/ufw/; rm -rf "$was"; fi; }
case "${1:-}" in
  keep) timer; rm -rf "$was"; echo "Kept. SSH: keys only, through Tailscale only. Firewall: on."; exit 0;;
  undo) undo; timer; echo "Everything is as it was."; exit 0;;
  "") ;;
  *) echo "Use: secure.sh, secure.sh keep or secure.sh undo"; exit 1;;
esac
who="${SUDO_USER:-}"; home="$(getent passwd "$who" | cut -d: -f6)"
[ -n "$who" ] && grep -qE '^(ssh|ecdsa|sk)-' "$home/.ssh/authorized_keys" 2>/dev/null || { echo "No SSH key is stored for '$who', so nothing was changed: you would be locked out."; exit 1; }
ip link show tailscale0 >/dev/null 2>&1 || { echo "Tailscale is not running, so nothing was changed."; exit 1; }
ufw status | grep -q "Status: active" && { echo "The firewall is on already, so nothing was changed."; exit 1; }
timer
rm -rf "$was"; cp -a /etc/ufw "$was"
install -m 700 "$me" /root/laris-secure.sh
systemd-run --quiet --collect --on-active="${WAIT:-300}" --timer-property=AccuracySec=1s --unit=laris-undo /bin/bash /root/laris-secure.sh undo
trap 'echo "Something failed: taking it back."; undo; timer' ERR
mkdir -p /etc/ssh/sshd_config.d
printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n' > "$conf"
ssh_again
[ "$(sshd -T | grep -cE '^(passwordauthentication|kbdinteractiveauthentication|permitrootlogin) no$')" = 3 ]
ufw default deny incoming >/dev/null; ufw default allow outgoing >/dev/null
ufw allow in on tailscale0 to any port 22 proto tcp >/dev/null
ufw allow 41641/udp comment 'Tailscale, direct connections' >/dev/null
ufw --force enable >/dev/null
if [ -n "${SITE-https://larisniaga.com/ready}" ]; then sleep 5; curl -fsS -m 20 --retry 3 --retry-all-errors -o /dev/null "${SITE-https://larisniaga.com/ready}"; echo "larisniaga.com still answers."; fi
trap - ERR
ufw status
echo; echo "Done, for 5 minutes. Now open a NEW window, connect again and run:  sudo bash secure.sh keep"
echo "If you cannot get in, just wait: it takes itself back."
