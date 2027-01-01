# Bots

Admin-run characters that work the economy when few people are online. The
program in `bots/` is a separate client: it shares no code with the server and
talks the same protocol as the game. Bots follow every rule players follow.
They can be seen, fought, killed and looted.

| Type | Works | Sells |
| --- | --- | --- |
| Woodcutter | Fells trees with an axe | Refined wood |
| Miner | Mines rocks with a pickaxe | Metal |
| Essence hunter | Fights monsters and picks up their essence, special ingredients and gold | Knowledge materials |
| Crafter | Buys materials on the auction house and makes gear at the bench in its home town | Weapons, armour, jewellery and tools, on the auction house |
| Trader | Buys that gear on the auction house and carries it over the roads | The same gear, at the Black Market |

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

The home town needs its services: an auctioneer and all three refineries of the
trade, an auctioneer and a crafting bench for crafters, or only an auctioneer for
traders. A new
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

`--kind` is `wood`, `ore`, `essence`, `craft` or `trade`. `--carry` fixes how much they bring home.

## Bots page

- **New group:** type, map to work on, home town, number of bots and starting
  gold. Only new characters get the gold. The page suggests 100, 1000 for
  crafters and 2000 for traders, who must buy before they can sell anything. The bots join spread over half a minute.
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

Woodcutters and miners can work where the map has trees or rocks. Hunters choose
their own map, as described below. The map of their group only counts until the bot
program has read the monster list.

Maps differ in danger. In a five-minute test, four hunters in the Desert won 12
fights without a death. Four in the Wetlands won 8, died twice and often had to
run. Gatherers also die there now and then, and a few deaths in a row can leave
one without gold.

Keep the key secret and out of git. To change it, delete the file and restart.

## Accounts

- `BotLogin` (`0x000A`) carries the key, a name and a look. The server accepts
  it only from its own machine.
- The first sign-in creates the account with the role `bot`, the group's
  starting gold and, for gatherers, a plain tool or weapon.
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

**Gear.** Woodcutters and miners buy their tool from the blacksmith for 100 gold,
or on the auction house if it is cheaper there. He sells the tier 1 pickaxe and
woodcutting axe and nothing else. Every weapon and piece of armour comes from the
auction house, made by crafters or players.

The first armour only has to leave the price of the tool or weapon. For every
further piece a bot must keep enough gold to buy a plain outfit again, because a
death takes all gear but no gold. What is left goes into better gear: it replaces
the weakest piece first and spends up to 40% of that gold on one piece. If nobody
sells anything better, it orders a piece, up to three at once. Hunters choose one
whose special ingredient is on sale or drops from a monster they can beat, which is
mostly tier 2. Every few minutes without a delivery a bot offers half as much again,
up to 12 times the usual cost of the materials or 40% of its gold. The old piece
goes on the auction house. Crafters stay in town and wear nothing.

A bot that cannot even pay for a tool walks to the nearest map with harmless animals
and hunts them with bare hands. Every monster carries 5 gold.

**Hunters.** Gathering is the safe job and hunting the risky one. A hunter reads
the strength and drops of all monsters from the dashboard every 5 minutes, so edits
on the Monsters page count. From its weapon and health it works out what a fight
would cost, and leaves alone:

- monsters that would take more than 45% of its health, or 70% if they never attack
  first on that map
- monsters with others so close that the fight would take more than 70%
- monsters more than two tiers above its weapon
- maps where more than 30% of the monsters would attack it and win

Of the rest it looks for the best pay per hour. Special ingredients count far more
than their price, and most when a crafter is asking for them. On the road it prefers
maps with fewer monsters that could kill it. It hunts at home or
on a neighbouring map, and with a tier 3 weapon up to two maps away. Every trip it
chooses again, less often a map where it was beaten. It rests to 85% of its health
or more before the next fight. After a death it buys or orders a new weapon, and
hunts what bare hands can beat until it has one.

The dashboard does not show what poison or bleeding does. So hunters compare the
health a fight cost with what they expected, and share that until the bot program
restarts. `bots/src/guide.rs` has the numbers.

**Teams.** A hunter too weak for a monster that never attacks first, like the Crystal
Serpents in Palegrave, calls others to it. Up to five meet next to it, wait until
they are strong enough together, and attack at once. Whoever lands the last blow
gets the loot. If nobody comes within 40 seconds it tries elsewhere,
or after 150 seconds when others are on their way to the map. Hunters go up
to three maps away for this, and rather where others already look for company. This is how
hunters without any gear get the first ingredients. `bots/src/party.rs` has the
board they share.

A hunter that finds a special ingredient takes it straight to the auction house and
sells it to the highest bidder. Hunters use the city closest to where they are,
because both share one auction house.

**Fights.** A bot clicks its target again and again. One click is enough for
players and bots: the server keeps following and swinging until the hero walks
away, picks another target or cancels. A bot also uses a weapon, shield or leg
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
matches a cheaper seller but does not undercut. With 60 unsold materials left in the bag it takes a break of a few
minutes.

| Tier | 1 | 2 | 3 | 4 | 5 | 6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First asking price for a material | 8 | 14 | 22 | 34 | 55 | 100 |
| Lowest price | 2 | 3 | 5 | 8 | 13 | 25 |

The Black Market has no price list any more. Its first offer for a piece is 1.5
times what the materials cost at the first asking prices, and from there supply
and demand decide. See [black-market.md](black-market.md). `materials` in
`data/black_market.json` and `START` in `bots/src/market.rs` belong together: if
you change one, change the other.

## Crafters

A crafter picks a piece, puts buy orders for the materials on the auction house,
makes the piece at the bench, offers it on the auction house and picks the next
one. It never leaves town.

It prefers pieces that somebody has an open buy order for, that nobody offers yet,
whose materials are on sale, that bring a good profit and that belong to its
favourite group of recipes. It gives
up on a piece after 20 minutes without any new materials, and never spends more
than half its gold on one unless it is nearly broke.

For a special ingredient it bids what the buyer of the piece pays, without the other
materials and a small profit: 75% of that at first and all of it after 8 minutes.
So when hunters offer 3,000 gold for a sword, its ingredient is worth over 2,000 and
hunters go looking for it. With a buyer waiting it keeps the bid open for up to an
hour. A crafter stuck on a piece changes to one that pays at least twice as much when
nobody is asking for its ingredient yet. Hunters count such an order themselves, so
they set out before the crafter bids. When the ingredient for another ordered piece comes on sale meanwhile, it
makes that one first.

The first price is 15 to 30% above what the materials cost at that moment. Each
sale raises the price for that group and tier by 8%, up to 6 times the materials.
A piece nobody bought for 15 minutes gets 7% cheaper, down to 5% above the
materials. It matches a cheaper seller. With 10 to 16 pieces on offer it waits for
buyers.

## Traders

A trader buys gear on the auction house when the Black Market pays at least 15%
more for it, and takes it to Tollhaven over the roads. It leaves with 4 to 10
pieces, when the load is worth more than twice its free gold, or 20 minutes after
its first purchase. A second piece of the same kind counts for less, because every
sale lowers the price.

Whoever kills it on the way gets half the load, and the rest is gone. It keeps the
price of a new outfit and puts at most half of its free gold into one piece. It
remembers what the Black Market paid on its last visit, and starts with the first
offers after a restart.

Traders are what turns crafted gear into gold. Without them, or players who do the
same, crafters fill the auction house and stop. A crafter who sells well raises its
prices until traders earn little, so neither side takes all the profit.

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
