# Deploying to mmobpg.invoid.si

| Address | What it is |
| --- | --- |
| `https://mmobpg.invoid.si` | The website (`website/public`) |
| `https://mmobpg.invoid.si/admin` | The admin panel, only for the addresses in `/etc/apache2/mmobpg-admin-allow.inc` |
| `wss://mmobpg.invoid.si:4242` | The game. Apache adds the encryption and passes it to the server on 127.0.0.1:8088 |

Install or update:

```sh
tools/build_windows.sh   # the clients players download, whenever the game changed
tools/build_linux.sh
deploy/push.sh
ssh -t klavdio@153.5.165.55 sudo bash mmobpg-deploy/deploy/setup.sh
```

`setup.sh` installs what is missing, restarts the game (players are disconnected) and, once DNS points
to the server, gets a Let's Encrypt certificate that renews itself. An update keeps the players and the
world layouts saved on the server, except that the first update after 28 December 2026 takes all monsters and
NPCs off the maps once (`/opt/mmobpg/maps-emptied` marks that it happened). Other admin edits (quests, item stats, monster gear, NPC posts) are
replaced by the repository's files, so copy those back first. Each update saves everything to
`/var/backups/mmobpg`.

The players are in `/var/lib/mmobpg/mmo3d.sqlite`. Logs: `journalctl -u mmobpg -f`. Terrain previews in the
admin panel need Godot, which isn't installed there.
