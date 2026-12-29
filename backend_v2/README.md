# backend_v2

Rust event backend for MMO3D. This is the default server for the Godot client.
The event model, SQLite schema, content files, and dashboard UI follow the Java
implementation. Message payloads use fixed binary layouts in both directions,
and the Godot client encodes and decodes those layouts. The Java server under
`server/` remains the behavior reference and launches explicitly through
`server/run-java.sh`. Its older JSON wire format cannot serve the converted
client. Server data, maps, world edits, and admin assets live in this directory.

## Run

From the repository root:

```sh
backend_v2/run.sh 8088
backend_v2/run.sh --online
backend_v2/run.sh --online --bind 127.0.0.1
```

`--online` with no other arguments selects the private IPv4 address of the
default route on Linux and binds port 8088, matching the Java launcher. Pass
`--bind 127.0.0.1` for a loopback-only server. `server/run.sh` is an alias for
`backend_v2/run.sh`.

Options:

- Positional port, default `8088`.
- `--bind IPv4`, default `127.0.0.1`. Only loopback or private LAN addresses
  are accepted, same as the Java listener.
- `--root PATH`, default the repository root (or `$MMO_ROOT`). The process
  working directory may also be `server/` or `backend_v2/`.
- `--db PATH`, default `<root>/backend_v2/data/mmo3d.sqlite`.
- `--quests PATH`, default `<root>/data/quests.json`.
- `--dashboard-port N`, default `9090`. The dashboard tries ten more ports if
  the first is busy.
- `--online` is accepted. With no other arguments, `run.sh` selects the LAN
  address and binds port 8088.

`run.sh` builds a release binary with `cargo run`. The dashboard is at
`http://localhost:<dashboard-port>/admin`.

## Character homes

The existing character creation region byte selects First City (`town`, 1)
or Ashkari Bazaar (`desert`, 5). Registration without the customization flag
still creates a First City hero. The server stores `characters.home_city`
separately from the region and coordinates used when logging back in. Schema
initialization assigns First City to pre-existing characters without moving them.

On death outside an arena, the character returns to the home map's walkable
spawn. A cross-map revive uses the existing zone update with sequence zero
and waits for the client's zone-ready response. A client resuming after missing
this transfer receives the zone update again. Deploy client and server together
so the client recognizes unsolicited home transfers.

## Returning to character selection

An in-world client can send an empty `SwitchCharacter` request (`0x000C`).
The server saves and retires the hero, invalidates the resume ticket and
returns a fresh `CharacterList` (`0x8002`) on the same authenticated socket.
The next enter request goes through the usual character ownership checks.
`SignOut` still closes the connection. Deploy the server before enabling
the new menu option on clients.

For clients reporting build 19 or later, the roster ends with one i32 appearance
per character followed by one i64 carried gold balance per character, both in
roster order. Earlier clients retain the optional appearance block alone.
Bank deposits are excluded.

The guild greeting uses the existing guild chat payload with sender ID zero
and an empty name. Only the joining member receives this announcement.

## Current state

The Rust backend is the default server. Ported and covered by tests:

- Protocol framing, the message type table, and fixed binary message
  payloads for all client and server messages.
- Event queue ordering, the engine drain loop, panic and error isolation, and
  the event metrics service.
- Simulation thread tick loop with the Java timing rules.
- WebSocket sessions, movement, region transfer, and the shared message
  handlers.
- SQLite storage, migrations, accounts, inventory, auction, market, quests,
  social, chat, gathering, population, arena, raid, and combat.
- Dashboard routes and static files from `backend_v2/admin`.
- Password hashing in the Java PBKDF2 format, checked against Java vectors.

The online Godot tests for duels, starter quests, and movement pass against
this server. `tests/test_wire_smoke.gd` checks inspect, party, chat, trade,
auction, and arena payloads online. The full Java versus Rust
scenario replay has not run yet. The combat port is still being audited
against `server/src/main/java/com/example/mmo/application/Battle.java`.
The Java test harnesses under `server/test_*.sh` use Java fixtures by default.
`server/test_market_sync.sh` also accepts `BACKEND=rust`. Its Rust path creates
the accounts and gold through the admin API and applies the auctioneer position
from the Java fixture to the disposable database.

## Latency check

`server/test_market_sync.sh` runs three headless Godot clients through twelve
auction steps and checks the SQLite result after each step. `--impaired` routes
each client through a relay that delays both directions by 105 ms with 30 ms
jitter, holds 6 percent of segments an extra 110 ms, and performs five
connection cuts. Run it against the Rust server from the repository root:

```sh
GODOT=/path/to/godot BACKEND=rust BENCH=1 bash server/test_market_sync.sh --impaired
```

`BENCH=1` prints client wall time, server CPU time and memory, simulation
ticks, and event handler samples. The CPU percentage is the share of one core.
Wall time includes the relay delay and client startup. Handler timing is the
time spent inside `dispatch`, not network round-trip time. The script uses a
disposable SQLite file and keeps its logs in the printed temporary directory.

## Event rules

A single thread owns game state. Every trigger enters the event queue:

- A decoded client packet becomes a root session event.
- A connection open or close becomes a connection event.
- Each tick enqueues one `tick.tick` event, which returns the ordered stage
  events for that tick.
- Admin writes become events handled on the same thread.

A handler has the signature:

```rust
fn handle(sim: &mut Sim, event: DomainEvent) -> anyhow::Result<Vec<Event>>
```

Follow-up events run in the same drain, in the order returned, with the parent
event id recorded. The engine logs handler errors and catches panics; one bad
event does not stop the loop. `Event::name()` returns the stable dotted name
used by logs and as the `event_types` key in metrics. Each enum variant declares
that name explicitly, so Rust variant renames do not change dashboard keys.

Pure reads, packet formatting, and math stay ordinary functions. Anything that
changes state or sends from the loop is an event. Keep event variants small
and reusable; add a variant for one trigger only when no existing variant
describes it.

## Movement events

Handlers are module functions. `World` owns state, but its gameplay mutators
are crate-private and only the movement handlers call them. A request enters
as `movement.move_requested`. The handler asks the planner for a route, updates
the player's `MovementState`, and returns `movement.move_started` or
`movement.move_rejected`.

Each `tick.tick` returns `movement.tick`. That stage returns one
`movement.advance` for every moving player. The advance handler calls the
interpolation helper and returns `movement.tile_changed` and
`movement.arrived` when those facts occur. Spawn, teleport, chase, push,
relocate, revive, speed changes, and despawn use the same pattern.

A* search, path smoothing, geometry, and edge arithmetic are helpers called
inside a handler. They stay out of the queue because they do not schedule
another trigger or change state outside the handler that called them.

## Tick numbering

Two tick values exist and must not be mixed:

- `sim.tick` is zero-based and matches Java `GameLoop.getTickCount()` and
  `EventContext.currentTick()`. The engine compares scheduled due ticks with
  this value. `PlayerMovementAdvanceEvent` calls `world.advance(id,
  context.currentTick())` with it.
- The value passed to Java `TickListener.onTick(tickCount)` is
  `sim.tick + 1`. Snapshots, monster snapshots, battle steps, and dashboard
  publish use this value. Pass it explicitly in stage events.

A tick's stage list starts with the movement tick. Movement advances are
queued by that stage, so later tick stages run before the advances, matching
Java where `MovementTickEvent` is enqueued before `TickListenerEvent` and its
children land behind the listener event. Events enqueued by tick stages run
after the advances.

## Layout

| Path | Contents |
| --- | --- |
| `src/protocol/` | Frozen framing, message types, binary helpers |
| `src/events/` | Event domains, macro, queue, engine, metrics |
| `src/sim/` | Loop state, tick loop, dispatch, per-domain handlers |
| `src/net/` | WebSocket listener, connection task, outbound registry |
| `src/storage/` | SQLite schema, migrations, `PlayerStore` port |
| `src/security/` | Password hashing and verification |
| `src/admin/` | Dashboard HTTP routes and static files |
| `src/content/` | Region table and, later, content loaders |
| `src/config.rs` | CLI and path resolution |
| `src/runtime.rs` | Bind, spawn, signal handling, shutdown |
| `data/` | Inventory, monster, NPC post, and SQLite files |
| `maps/` | Navigation maps and their digest files |
| `world-edits/` | Monster, NPC, resource and safe zone layouts saved by the admin panel. Empty by default |
| `tests/world-edits/` | Layouts the tests use |
| `admin/` | Dashboard HTML, JavaScript, CSS, and monster portraits |
| `build/` | Navigation export stages, logs, and preview output |

## Port order

1. Storage: open the existing SQLite file, port the schema checks and each
   table access used by the Java server.
2. Content loaders for `data/*.json`, `backend_v2/maps`,
   `backend_v2/world-edits`, and `backend_v2/data/*.json`. Keep
   Gson-visible JSON shapes identical.
3. Navigation bootstrap and the Godot rebake path.
4. Messages, one group at a time, behind the shared admission gate from
   `MovementDispatcher.handle()`. Packet handlers stay thin; state changes
   go through domain events.
5. Dashboard routes, writes through the loop, reads direct.
6. Offline console and parity harness against the Java test suite and the
   Godot online tests.

## Direct trades

Deploy the Godot client and Rust server together. The social trade update
encodes each offer as a frozen flag (u8), last edit version (i64), item count
(u8), up to 14 pairs of bag slot string and inventory item, gold (i64) and
bag revision (i64). Only the two participants receive these offers.

- Trade (5) asks the other player, who gets social update 5 with the asker's
  id and name. The window opens when they send Trade back within 30 seconds.
  Cancel (8) declines.
- Offer (6) updates gold and optionally a single source slot and UID. An
  optional trailing i32 sets the total offered quantity from that slot.
  Zero removes it. Omission selects the entire stack.
- Confirm (7) freezes the sender's own offer and publishes a new version. The
  other side can keep editing until they confirm too. A confirmation of an
  outdated own offer fails.
- Exchange (9) approves the frozen version. It is refused until both offers
  are frozen, and both participants must approve.
  Cancel (8) releases the reservation before settlement.

Reservations live in memory. The server blocks a player's inventory requests
while their offer is locked and cancels if either bag revision changes, a participant leaves,
combat begins, or the trade times out. Gold and items stay in their original
bags until both revised bags and all crafted item transfers commit in one
SQLite transaction. A server restart drops pending reservations.

Run two Godot instances with --script tests/test_player_trade.gd and user
arguments --server=ws://127.0.0.1:19862 --region=town --temporary-bag and
--role=0 or --role=1 against a fresh disposable database.
