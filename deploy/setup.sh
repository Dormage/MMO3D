#!/bin/bash
# Install or update MMOBPG on the server. Run as root after deploy/push.sh:
#   sudo bash mmobpg-deploy/deploy/setup.sh
# Run it again once DNS points here: it then gets the certificate and opens port 4242.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run this with sudo." >&2; exit 1; }
from=$(cd "$(dirname "$0")/.." && pwd)
[ ! -e "$from/uploading" ] || { echo "The upload has not finished. Nothing was changed. Run deploy/push.sh again, then this." >&2; exit 1; }
name=mmobpg.invoid.si
game=/opt/mmobpg/game

echo "== Packages"
need=
for p in apache2 certbot rsync curl; do dpkg -s "$p" >/dev/null 2>&1 || need="$need $p"; done
[ -z "$need" ] || { apt-get update -q; DEBIAN_FRONTEND=noninteractive apt-get install -yq $need; }

echo "== Game server"
id mmobpg >/dev/null 2>&1 || useradd --system --home-dir /var/lib/mmobpg --shell /usr/sbin/nologin mmobpg
systemctl stop mmobpg 2>/dev/null || true
if [ -d $game ]; then
    # Players and everything the admin panel can change, before this update.
    save=/var/backups/mmobpg/$(date +%Y%m%d-%H%M%S)
    install -d -m 700 /var/backups/mmobpg "$save"
    cp -a /var/lib/mmobpg "$save/db"
    cp -a $game/data $game/backend_v2/data $game/backend_v2/world-edits --parents "$save"
    echo "Backup: $save"
fi
install -d /opt/mmobpg $game
# Quests, items and monsters can also be edited on the server. Those edits win too.
shipped=/opt/mmobpg/shipped
keep="data/quests.json data/equipment.json data/item_rules.json backend_v2/data/monster_roster.json backend_v2/data/monster_drops.json"
if [ ! -d $shipped ] && [ -d $game/data ]; then
    # Updates before this one replaced the files, so take edits from the backups made that day.
    for f in $keep; do [ ! -e "$game/$f" ] || install -m 644 -D "$game/$f" "$shipped/$f"; done
    for old in /var/backups/mmobpg/20261228-1[3-9]*; do
        [ ! -d "$old$game" ] || python3 "$from/deploy/keep_edits.py" $shipped "$old$game" $game $game
    done
fi
# World layouts saved on this server win over the ones in the repository.
rsync -a --delete --chown=root:root --exclude=/backend_v2/world-edits --exclude=/backend_v2/build \
    $(printf -- '--exclude=/%s ' $keep) "$from/game/" $game/
python3 "$from/deploy/keep_edits.py" $shipped $game "$from/game" $game
for f in $keep; do install -m 644 -D "$from/game/$f" "$shipped/$f"; done
install -d $game/backend_v2/world-edits
if [ ! -f /opt/mmobpg/maps-emptied ]; then
    # Once: take every monster and NPC off the maps, to be placed again from the
    # admin panel. Safe zones and resources stay. The backup above has the old files.
    for map in town wetlands island graveyard desert ruins2 pines sobioor dragon_lair cave2; do
        rm -f $game/backend_v2/world-edits/$map.json $game/backend_v2/world-edits/$map-npcs.json
    done
    touch /opt/mmobpg/maps-emptied
    echo "Monsters and NPCs removed from all maps"
fi
install -d $game/backend_v2/build
chown -R mmobpg:mmobpg $game/data $game/backend_v2
chmod -R u=rwX,go=rX $game
install -m 644 "$from/deploy/mmobpg.service" "$from/deploy/mmobpg-bots.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable -q mmobpg mmobpg-bots
systemctl restart mmobpg

echo "== Website"
install -d /var/www/mmobpg
rsync -a --delete --chown=root:root --chmod=D755,F644 --exclude=/.well-known --exclude=/downloads "$from/web/" /var/www/mmobpg/
install -d /var/www/mmobpg/downloads
for f in MMOBPG-Windows.zip MMOBPG-Linux.tar.gz; do
    [ -f "$from/downloads/$f" ] || continue
    mv -f "$from/downloads/$f" /var/www/mmobpg/downloads/
    chown root:root "/var/www/mmobpg/downloads/$f"
    chmod 644 "/var/www/mmobpg/downloads/$f"
done
if [ -d "$from/downloads/updates" ]; then
    # Hard links, so the updates take the space once. The list goes last: it names the others.
    new=/var/www/mmobpg/downloads/updates
    install -d $new
    rsync -a --exclude=/latest.json --exclude=/.partial --link-dest="$from/downloads/updates/" "$from/downloads/updates/" $new/
    install -m 644 "$from/downloads/updates/latest.json" $new/latest.json.new
    mv -f $new/latest.json.new $new/latest.json
    rsync -a --delete --exclude=/latest.json --exclude=/.partial --link-dest="$from/downloads/updates/" "$from/downloads/updates/" $new/
fi
install -m 644 "$from/deploy/apache/mmobpg-site.inc" /etc/apache2/mmobpg-site.inc
install -m 644 "$from/deploy/apache/mmobpg-tuning.conf" /etc/apache2/conf-available/mmobpg-tuning.conf
if [ ! -f /etc/apache2/mmobpg-admin-allow.inc ]; then
    # sudo hides the caller's address, so read it from the ssh session above it.
    me= pid=$$
    while [ -z "$me" ] && [ "${pid:-0}" -gt 1 ]; do
        me=$(tr '\0' '\n' < /proc/$pid/environ 2>/dev/null | sed -n 's/^SSH_CLIENT=\([^ ]*\).*/\1/p' || true)
        pid=$(awk '/^PPid/{print $2}' /proc/$pid/status 2>/dev/null || true)
    done
    { echo "# Who may open the admin panel, one 'Require ip' line each."
      echo "# After a change: sudo systemctl reload apache2"
      echo "Require ip 127.0.0.1 ::1"
      [[ "$me" =~ ^[0-9a-fA-F.:]+$ ]] && echo "Require ip $me" || true; } > /etc/apache2/mmobpg-admin-allow.inc
fi
a2enmod -q proxy proxy_http ssl >/dev/null
a2enconf -q mmobpg-tuning >/dev/null
a2dissite -q 000-default >/dev/null 2>&1 || true

live=/etc/letsencrypt/live/$name/fullchain.pem
put() {
    install -m 644 "$from/deploy/apache/$1.conf" /etc/apache2/sites-available/mmobpg.conf
    a2ensite -q mmobpg >/dev/null
    apache2ctl configtest
    systemctl enable -q apache2
    systemctl restart apache2
}
if [ ! -f "$live" ]; then
    put http
    mine=$(ip -4 route get 1.1.1.1 | sed -n 's/.* src \([0-9.]*\).*/\1/p')
    if [ "$(getent ahostsv4 $name | awk 'NR==1{print $1}')" = "$mine" ]; then
        echo "== Certificate (Let's Encrypt asks for an email and its terms)"
        certbot certonly --webroot -w /var/www/mmobpg -d $name --deploy-hook "systemctl reload apache2" || true
    else
        echo "!! $name does not point to $mine yet, so there is no https and no game port."
        echo "!! Add the DNS record, wait for it, then run this script again."
    fi
fi
[ ! -f "$live" ] || put https

echo "== Status"
for i in $(seq 40); do curl -fs -o /dev/null http://127.0.0.1:9090/api/leaderboard && break; sleep .5; done
# The server writes the bot key when it starts for the first time.
systemctl restart mmobpg-bots || true
systemctl --no-pager --lines=5 status mmobpg | head -20 || true
ss -ltn | awk '$4 ~ /:(80|443|4242|8088|9090)$/{print $4}'
echo "Bots: $(systemctl is-active mmobpg-bots || true)"
command -v ufw >/dev/null && ufw status || true
echo "Version $(cat $game/VERSION). Admin allowed from:"; grep ^Require /etc/apache2/mmobpg-admin-allow.inc
