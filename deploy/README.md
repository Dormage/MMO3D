# Deploying to mmobpg.invoid.si

| Address | What it is |
| --- | --- |
| `https://mmobpg.invoid.si` | The website (`website/public`) |
| `https://mmobpg.invoid.si/admin` | The admin panel, only for the addresses in `/etc/apache2/mmobpg-admin-allow.inc` |
| `wss://mmobpg.invoid.si:4242` | The game. Apache adds the encryption and passes it to the server on 127.0.0.1:8088 |

Install or update:

```sh
python3 tools/release_clients.py   # a new client version, whenever the game changed
deploy/push.sh
ssh -t klavdio@153.5.165.55 sudo bash mmobpg-deploy/deploy/setup.sh
```

The server is always right about its data: players, map layouts, and quests, items and monsters edited in
the panel stay as they are there. An update only adds to them. `CLIENTS=no deploy/push.sh` leaves out the
clients, and `CLIENTS=update` uploads only the updates for installed games. `setup.sh` installs what is missing, restarts the game (players are disconnected) and, once DNS points
to the server, gets a Let's Encrypt certificate that renews itself. An update keeps the players and the
world layouts saved on the server, except that the first update after 28 December 2026 takes all monsters and
NPCs off the maps once (`/opt/mmobpg/maps-emptied` marks that it happened). Other admin edits (quests, item stats, monster gear, NPC posts) are
replaced by the repository's files, so copy those back first. Each update saves everything to
`/var/backups/mmobpg`.

## Client versions

`data/client_version.json` holds the client's version (`build`) and the oldest one the server admits (`oldest`).
Installed games look at `/downloads/updates/latest.json` when they start, download the changed files into the
player's data folder and restart. `release_clients.py --oldest N` makes the update required for versions below N.
When Godot, `project.godot` or `scripts/updater.gd` changed, the game also updates its installed files, and goes
back by itself if the new ones do not start. Players who keep the game in a write-protected folder, and versions
older than the updates we keep online, get the download page. An update that does not reach the login screen in three starts is taken off again, and the player can try it once more from the start screen. Updates are signed with `~/.config/mmobpg/update-key.pem`. Keep a copy of that file somewhere
safe: without it, installed games refuse every update.

The players are in `/var/lib/mmobpg/mmo3d.sqlite`. Logs: `journalctl -u mmobpg -f`. Terrain previews in the
admin panel need Godot, which isn't installed there.
