# Bots

Admin-run characters that work the economy when few people are online. The
program in `bots/` is a separate client: it shares no code with the server and
talks the same protocol as the game. Bots follow every rule players follow.
They can be seen, fought, killed and looted.

| Type | Works | Sells |
| --- | --- | --- |
| Woodcutter | Fells trees with an axe | Refined wood |
| Miner | Mines rocks with a pickaxe | Metal |
| Essence hunter | Fights monsters and picks up their essence and gold | Knowledge materials |
| Crafter | Buys materials on the auction house, makes gear at the bench at home and carries it to the Black Market | Weapons, armour, jewellery and tools |

The first three live the same way: buy gear in the home town, walk to the map
they work on, bring the goods home, refine them and sell them on the auction
house. After a death they buy new gear and go again.

**Bots walk.** They use the road portals between the maps, never the teleporter
in a town (Fairy Brenda), which is there for testing and will go away. The server
tells them where the portals are, so moving one in the map editor is enough.
They take the shortest way and go around a map where they were killed in the last
10 minutes if there is another road. On the way they recover in the safe ring of a
portal, then run to the next one without stopping to fight.

## Running

The home town needs its services: a blacksmith, an auctioneer and all three
refineries of the trade, or an auctioneer and a crafting bench for crafters. A new
server has none until they are placed in the dashboard's NPC editor. Any map
with these services can be a home. The Bots page names the missing ones and
does not start a group without them.

Start the server with a key file. The server creates the file, readable only
by its owner, if it does not exist. Without this option no bot can sign in.

```bash
./backend_v2/run.sh --online --bind 127.0.0.1 --bot-key-file ~/.mmo-bot.key
```

Then start the bot container on the same machine and open the **Bots** page of
the dashboard:

```bash
./bots/run.sh ~/.mmo-bot.key
```

On the public server `deploy/setup.sh` does both: the key is
`/var/lib/mmobpg/bot.key`, and the service `mmobpg-bots` runs the bots.

`docker logs -f mmo-bots` shows what the bots do, `docker stop mmo-bots` ends
them all. The container starts again by itself after a reboot unless it was
stopped. If the server is bound to a LAN address, add
`--server ws://<that address>:8088`.

The container holds one static program: no server code, and no shell. It runs read-only as your user and reads only the key.

For testing without the dashboard, name the bots yourself:

```bash
cargo run --release --manifest-path bots/Cargo.toml -- --key-file ~/.mmo-bot.key --names Alder,Marn --kind ore --map island --carry 3-6
```

`--kind` is `wood`, `ore`, `essence` or `craft`. `--carry` fixes how much they bring home.

## Bots page

- **New group:** type, map to work on, home town, number of bots and starting
  gold. Only new characters get the gold. The page suggests 100, and 1000 for
  crafters, who must buy materials before they can sell anything. The bots join spread over half a minute.
- **Limit:** the most bots of one type on one map, 4 by default. A new group
  that does not fit is refused. All groups together hold at most 400 bots, which
  leaves 112 connections for players.
- **Stop** and **Stop all bots** take effect within about 3 seconds.
- **Remove** frees the characters. They keep their gold and orders, and the next
  new group of the same type uses them first.

The server picks the names and stores the groups in the database. The bot
program asks `POST /api/bots/sync` for its orders every 3 seconds, using the
key, and reports what each bot is doing. While the dashboard does not answer,
the bots carry on.

Woodcutters and miners can work where the map has trees or rocks. Hunters can
work where monsters are.

Maps differ in danger. In a five-minute test, four hunters in the Desert won 12
fights without a death. Four in the Wetlands won 8, died twice and often had to
run. Gatherers also die there now and then, and a few deaths in a row can leave
one without gold.

Keep the key secret and out of git. To change it, delete the file and restart.

## Accounts

- `BotLogin` (`0x000A`) carries the key, a name and a look. The server accepts
  it only from its own machine.
- The first sign-in creates the account with the role `bot`, the group's
  starting gold and an empty bag, so a new bot is not worth farming.
- A bot account has no password, and a name that belongs to a person is refused.
- Bots are left off the gold and arena leaderboards. The dashboard shows their
  role and does not let it be changed.
- Once it has joined, a bot is on the dashboard's Players page like any other
  account, with its inventory, gold, orders and what it is doing. Admins can
  edit its gear and rename it; see [players-page.md](players-page.md).

## Behaviour

Traits come from the name and stay the same after a restart: pace, laziness,
how much to carry, favourite refinery, weapon and armour, caution, asking
prices. Choices are random: which tree, rock or monster, detours, pauses, where
exactly to stand.

**Gear.** Everything comes from the blacksmith. A bot first buys its tool or
weapon, then one piece of armour after another. The first armour only has to
leave the price of the tool. For every further piece it must keep enough gold to
buy everything it owns again, because a death takes all gear but no gold. A
hunter who cannot pay for its favourite weapon buys the plain sword.

A bot that cannot even pay for a tool hunts harmless animals near home with bare
hands. Every monster carries 5 gold, so two of them pay for a new one.

**Fights.** Every swing is a click, as for players, with a weapon, shield or leg
skill now and then. A bot runs for the nearest road portal or the auctioneer when its health
gets low, unless the monster is nearly dead, and rests before going back. It
also runs when a player attacks. It avoids the place where that happened for 10
minutes.

The server refuses very long walks in one click, so a bot far from the gate
walks back in stages.

**Choosing work.** Near is better. Trees and rocks with monsters around them
are less likely, those near bosses hardly ever. Hunters prefer monsters that
stand alone, leave bosses, chests and other people's fights alone, and go less
often for a kind of monster that beat them. They forget that when the bot
program restarts.

## Prices

One order per material holds at most 99. When stock
sold since the last visit the price rises 8%, otherwise it falls 7%. A bot
matches a cheaper seller but does not undercut. Prices never fall to what the
blacksmith pays (5 gold per tier), so nobody can buy from bots and resell there at
a profit. With 60 unsold materials left in the bag it takes a break of a few
minutes.

| Tier | 1 | 2 | 3 | 4 | 5 | 6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First asking price for a material | 8 | 14 | 22 | 34 | 55 | 100 |
| Lowest price | 6 | 11 | 16 | 21 | 26 | 40 |
| Black Market, weapon | 150 | 750 | 3,200 | 13,500 | 60,000 | 300,000 |
| Black Market, armour | 100 | 560 | 2,400 | 10,000 | 45,000 | 225,000 |
| Black Market, jewellery and capes | 110 | 580 | 2,400 | 10,000 | 45,000 | 230,000 |

The two belong together. The Black Market pays about 1.5 times what the materials
of a typical piece cost at the first asking price. The difference pays for the
work, the walk and the loads that never arrive. If you change one, change the
other: `START` in `bots/src/market.rs` and `data/black_market.json`. The Black
Market must stay above what the blacksmith gives for the materials, or gear is
worth more in pieces; a test checks that. A rule saved in the dashboard replaces
the one in the file.

## Crafters

A crafter picks a piece the Black Market pays well for, puts buy orders for the
materials on the auction house, makes the piece at the bench and picks the next
one. Each has a favourite group of recipes and prefers materials that are on
sale. It gives up on a piece after 20 minutes without any new materials.

With 2 to 5 pieces, depending on the bot, it walks to the Black Market in
Tollhaven, sells them and walks back. It leaves earlier when the load is worth
more than the gold it has left, or after 25 minutes. Whoever kills it on the way
gets half the load, and the rest is gone.

It never bids so much that the piece would bring less than 1.3 times its
materials, and never more than half of its free gold for one piece. The price of
a whole new outfit is not free. It remembers what the Black Market paid on its
last visit, and starts with the standard prices after a restart.

## Whispers

A bot answers a whisper after a few seconds with a greeting, its name and what
it does. Someone who writes again within 10 minutes gets a shorter answer, at
most one every 8 seconds. Bots never start a conversation and ignore the public
channels. `Voice::answer` in `bots/src/chat.rs` picks the words.

## Load test

Measured on 2026-12-27 with all bots in town, server and bots on one 16-core
machine. Percentages are of one core. The desktop was in use, so treat them as
rough.

| Woodcutters in town | 10 | 50 | 100 |
| --- | ---: | ---: | ---: |
| Server ticks per second (target 100) | 100 | 100 | 100 |
| Simulation thread | 5-6% | 10-12% | 14-27% |
| Longest single event (a tick has 10 ms) | 1-3 ms | 3-8 ms | 7-9 ms |
| Data sent to each client | 9 kB/s | 29 kB/s | 55 kB/s |
| Bot program, CPU | 2% | 8% | 11-17% |
| Bot program, memory | 6 MB | 17 MB | 30 MB |
| Game client in town, frames per second | - | 73 | 39-52 |

The game client reaches 82 frames per second without bots (integrated GPU). It
pays for every hero on the map, also the ones off screen.

**Trees are the real limit.** Rocks come back at the same rate. A map has 10 trees, and each comes back 25
seconds after it was felled. That allows about 16 trees a minute. Eight bots
felled 12 a minute, and 100 bots only 15.6, leaving nothing for players. Keep
it to 3 or 4 woodcutters and as many miners per map.

One server takes 512 connections, bots and players together.

Measured with bots started by name:

| Bots | Where | Ticks per second (target 100) | Simulation thread | Longest event | Data sent |
| ---: | --- | ---: | ---: | ---: | ---: |
| 130 | all in town | 100 | 19% | 9 ms | 11 MB/s |
| 300 | all in town | 100 | 36% | 10 ms | 61 MB/s |
| 512 | all in town | 99 | 54% | 43 ms | 145 MB/s |
| 504 | seven maps | 100 | 42% | 10 ms | 26 MB/s |

Measured on a laptop on battery, whose clock drops when it is not busy, so a
server on mains power should do better.

**The network is now the limit for one crowded map.** Everyone is told about
everyone else, so twice the crowd means four times the data. A gigabit line
carries at most 125 MB/s, which is roughly 450 players in one place.

## Not built yet

Buying crafted gear, from players or from crafters.
