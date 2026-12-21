# backend_v2

Rust replacement for the Java server. The Godot client stays unchanged: the
wire protocol, SQLite schema, content files, and dashboard UI are the same.
The Java server under `server/` remains the reference while parity is checked.

## Run

From the repository root:

```sh
backend_v2/run.sh 8088
backend_v2/run.sh --online --bind 127.0.0.1
```

Options:

- Positional port, default `8088`.
- `--bind IPv4`, default `127.0.0.1`. Only loopback or private LAN addresses
  are accepted, same as the Java listener.
- `--root PATH`, default the repository root (or `$MMO_ROOT`). The process
  working directory may also be `server/`.
- `--db PATH`, default `<root>/server/data/mmo3d.sqlite`.
- `--quests PATH`, default `<root>/data/quests.json`.
- `--dashboard-port N`, default `9090`. The dashboard tries ten more ports if
  the first is busy.
- `--online` is accepted and ignored.

`run.sh` builds a release binary with `cargo run`. The dashboard is at
`http://localhost:<dashboard-port>/admin`.

## Current state

This is the architecture scaffold. Ported and tested:

- Protocol framing, the 100-value message type table, and the binary reader
  and writer. Golden frames captured from Java are in the codec tests.
- Event queue ordering, the engine drain loop, panic and error isolation, and
  the event metrics service.
- Simulation thread tick loop with the Java timing rules: 10 ms tick, first
  tick immediately, up to five catch-up ticks, then reschedule from now.
- WebSocket accept loop with per-connection tasks, frame decoding, and an
  outbound registry.
- Dashboard static file serving from `server/src/main/resources/admin` and
  the `/api/status` and `/api/metrics` routes.
- SQLite schema creation in the Java DDL order, legacy quest and auction
  migration, and opening the configured database at startup. Java and Rust
  servers can open each other's database files.
- Password hashing in the Java PBKDF2 format, checked against Java vectors.
- Account, character, inventory reads, travel and saves, quests, arena
  ratings, chat history, action logs, and dashboard character summaries.

Not ported yet:

- Inventory writes that update crafted item history and the market, plus the
  market, auction, and trade tables. `PlayerStore` read methods and account
  methods are in place; the write paths come with those modules.
- Inbound packets close the connection with a log line. Message handlers,
  sessions, world state, and the remaining dashboard routes come next.
- The `/api/status` counters show zero until the 20-tick dashboard stage is
  ported.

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

## Port order

1. Storage: open the existing SQLite file, port the schema checks and each
   table access used by the Java server.
2. Content loaders for `data/*.json`, `server/maps`, edits, and inventory
   files. Keep Gson-visible JSON shapes identical.
3. Navigation bootstrap and the Godot rebake path.
4. Messages, one group at a time, behind the shared admission gate from
   `MovementDispatcher.handle()`. Packet handlers stay thin; state changes
   go through domain events.
5. Dashboard routes, writes through the loop, reads direct.
6. Offline console and parity harness against the Java test suite and the
   Godot online tests.
