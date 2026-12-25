# Road portal network — placement survey and implementation

**Date:** 2026-12-25  
**Scope:** planning survey plus the implemented network, Bazaar west gate, and navigation rebake.  
**World layout (corrected):** north is `-Z`; **Flying Islands is Cave 1 in the NW corner**; **Living Wetlands is in the S slot** (the former Forest 2 position); the **SE Cave 2 is the future map**.

![Portal placement overview](portal_plan_overview.png)

## Result

All **10 existing road links** are implemented: **20 live portal endpoints** (4 at Second City, 3 each at Sobioor and Pines, 2 at each other existing map), each with a single destination and matched arrival approach. The **2 future Cave 2 links** are reserved in the same data but remain inactive until Cave 2 exists (Cave 2 north, west, and the existing east and south sockets on Living Wetlands and Gy Graveyard).

- **2 future sockets already on existing roads** — **Living Wetlands east** and **Gy Graveyard south**.
- **2 future Cave 2 sockets** will be needed when that map exists (Cave 2 north and west).
- The road-portal prefab is the Black Dragon Lair ring extracted from its GLB and reused at **0.4×**, with a direct one-click interaction. The retained debug teleporter menus and service bodies are unchanged.
- **Ashkari Bazaar west is now open**: the new west arch, stone frame, reused south-gate glass glazing, and a 6.2° road ramp connect the city's west street to the portal pad at `(-72, 0)`. The **First City north** route still uses its existing outer trail, reached through the east or west gate; no north gate was added.

## Map mapping

| Diagram | Region id | Game name |
| --- | --- | --- |
| Centre Cemetery/Ruins | `ruins2` | Second City |
| City 1 (SW) | `town` | First City |
| City 2 (NE) | `desert` | Ashkari Bazaar |
| Forest 1 (W) | `pines` | Pines |
| **Cave 1 (NW)** | **`island`** | **Flying Islands** |
| Desert 1 (N) | `sobioor` | Sobioor |
| Desert 2 (E) | `graveyard` | Gy Graveyard |
| Forest 2 / S slot | `wetlands` | Living Wetlands |
| Cave 2 (SE) | — | Future map |
| Off-grid | `dragon_lair` | Black Dragon Lair |

## Link plan

| Link id | Side A | Side B | Status |
| --- | --- | --- | --- |
| `ruins2-sobioor` | Second City N | Sobioor S | existing |
| `ruins2-graveyard` | Second City E | Gy Graveyard W | existing |
| `ruins2-wetlands` | Second City S | Living Wetlands N | existing |
| `ruins2-pines` | Second City W | Pines E | existing |
| `town-pines` | First City N | Pines S | existing |
| `town-wetlands` | First City E | Living Wetlands W | existing |
| `desert-graveyard` | Ashkari Bazaar S | Gy Graveyard N | existing |
| `desert-sobioor` | Ashkari Bazaar W | Sobioor E | implemented via new west gate |
| `island-sobioor` | Flying Islands E | Sobioor W | existing |
| `island-pines` | Flying Islands S | Pines N | existing |
| `cave2-graveyard` | Cave 2 N | Gy Graveyard S | future |
| `cave2-wetlands` | Cave 2 W | Living Wetlands E | future |

## Portal sites

Coordinates are Godot world-space `(x, z)` in metres. `y` is the surveyed collision floor at the portal centre. The approach point is 2.5–3 m back along the road toward the map interior; it is the intended arrival/turn-in point when teleporting in from the paired side.

| Portal id | Map | Side | Goes to | Portal x,z | y | Approach x,z | Existing road / exit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `ruins2_N` | Second City | N | Sobioor | 4.0, -84.0 | 0.89 | 4.0, -81.0 | north gate ramp |
| `ruins2_E` | Second City | E | Gy Graveyard | 81.0, -20.0 | 1.06 | 78.0, -20.0 | east gate ramp |
| `ruins2_S` | Second City | S | Living Wetlands | 5.2, 34.0 | 0.71 | 5.2, 31.0 | south gate ramp |
| `ruins2_W` | Second City | W | Pines | -73.0, -29.0 | 0.88 | -70.0, -28.5 | west gate ramp |
| `sobioor_W` | Sobioor | W | Flying Islands | -110.0, 0.0 | 0.74 | -107.0, 0.0 | west caravan causeway |
| `sobioor_E` | Sobioor | E | Ashkari Bazaar | 107.2, -24.0 | -0.71 | 106.2, -21.2 | east loop road, walkable side of edge |
| `sobioor_S` | Sobioor | S | Second City | 27.0, 80.0 | 1.96 | 26.2, 77.1 | south loop road |
| `pines_N` | Pines | N | Flying Islands | -82.0, -101.0 | 3.61 | -79.2, -99.9 | north trail |
| `pines_E` | Pines | E | Second City | 98.0, -30.0 | 4.08 | 96.9, -27.3 | east trail |
| `pines_S` | Pines | S | First City | 4.5, 88.0 | 0.00 | 4.5, 85.0 | south trail |
| `graveyard_W` | Gy Graveyard | W | Second City | -27.0, -22.0 | 1.00 | -27.0, -19.0 | west road end |
| `graveyard_N` | Gy Graveyard | N | Ashkari Bazaar | 0.0, -110.0 | 3.78 | 0.0, -107.0 | north road end |
| `graveyard_S` | Gy Graveyard | S | Cave 2 | 29.0, 63.0 | 0.05 | 28.5, 60.0 | south road end — future |
| `town_N` | First City | N | Pines | 15.0, -84.0 | 0.00 | 15.0, -81.0 | north outer trail; no north gate |
| `town_E` | First City | E | Living Wetlands | 112.0, -16.0 | 0.43 | 109.0, -16.0 | east trail |
| `desert_S` | Ashkari Bazaar | S | Gy Graveyard | 0.0, 67.0 | -3.76 | 0.0, 64.0 | south gate and trade road |
| `desert_W` | Ashkari Bazaar | W | Sobioor | -72.0, 0.0 | -5.97 | -69.5, 0.0 | **new west gate and 20 m road ramp** |
| `wetlands_N` | Living Wetlands | N | Second City | -20.73, -32.61 | 0.19 | -19.85, -29.6 | north bridge far landing |
| `wetlands_W` | Living Wetlands | W | First City | -29.09, 12.5 | 0.78 | -26.7, 10.65 | west bridge far landing |
| `wetlands_E` | Living Wetlands | E | Cave 2 | 40.4, 12.38 | 0.89 | 37.5, 12.5 | east bridge far landing — future |
| `island_E` | Flying Islands | E | Sobioor | 74.0936, -11.8243 | 7.04 | 71.2, -11.82 | east bridge far landing |
| `island_S` | Flying Islands | S | Pines | 50.6543, 32.3447 | 2.00 | 46.4, 27.9 | south-east bridge far landing |

The exact numeric data, including approach floor heights, is in `sites.json`.

## Implemented network

### Road portal routing and authority

- `data/road_portals.json` is the single source of truth: 24 portal records, 10 active links, 2 future Cave 2 links.
- Client: `scripts/road_portal.gd` builds the 0.4× prefab from the lair GLB; `scripts/road_portals.gd` spawns this region's endpoints, orients them down the road, resolves the paired arrival, and handles a direct click on layer 16. The click either travels immediately or walks the player to the portal first.
- Server: `backend_v2/src/content/road_portals.rs` parses and validates the same JSON; `World::teleport` accepts a road pair only when the player is within 2450 mm of that link's origin endpoint and lands at the paired approach. Debug hub travel still requires service 108 and the town↔non-town rule.
- Offline previews retain the arrival across a scene reload with `RegionState.pending_arrival`; online travel uses the existing server zone update.

### Ashkari Bazaar west gate — implemented

The wall's real west face is at **`x=-52.0`** (the inner face is at about `x=-50.98`), not `x=-58`; the city wall is a single imported `SM_rampart` mesh. The gate is therefore cut at the wall: an arch of radius 2.6 m, centred at `z=0`, floor `y=-3.8`, springline `y=0.2`, top `y=2.8`.

- The rendered shell discards the arch in `shaders/ashkari_shell.gdshader`; collision skips the matching triangles in `scripts/region_map.gd`. A generated stone frame, a 0.5 m tunnel through the wall, hides the triangle edges.
- The south gate's `Gate_Glass_6_8` and `Gate_Fire_6_8` meshes are reused on the west face; the large south gatehouse is not duplicated.
- A 20 m ramp runs from `(-52, -3.8, 0)` to the portal pad at `(-72, -5.974, 0)`, with collision and a matching client/server navigation lane. The existing west street reaches the inside of the gate at `x=-50`.
- The portal site stays `(-72, 0)`; its approach stays `(-69.5, 0)`. The outside desert remains connected to the city's southern route, so the gate adds the direct road-matched west exit.

### Other kept agreements

- **First City north:** the outer trail is the route; no north gate was added. The town's animated gates remain east/west only.
- **Visual scale:** the lair ring is 4.35 m outer / 3.10 m inner radius; the road prefab reproduces the extracted meshes at 0.4×.
- **World slots:** Flying Islands is Cave 1 in the NW; Living Wetlands is the S slot; the SE Cave 2 remains future. The swapped pairings are in the link table above.

## Verification and artifacts

- **Client road portal, direct click:** `tests/test_road_portals.gd` — Pines north to Flying Islands south: `ROAD_ARRIVED region=island at=(46.4, 0.89758, 27.9) expected=(46.4, 0.86, 27.9) gap=0.04`, `ROAD_TEST failures=0`.
- **Client Bazaar west link:** `tests/test_bazaar_west_link.gd` — walks the west street, through the gate, down the ramp, clicks `desert_W`, lands at Sobioor east: `WEST_LANDED region=sobioor at=(106.2, -0.866449, -21.2) expected=(106.2, -0.869, -21.2) gap=0.00`, `WEST_TEST failures=0`.
- **Bazaar route regression:** `tests/test_bazaar_routes.gd` includes the new `west_road` and `west_pad` sites in its player-controller walk. The final suite reports `BAZAAR_ROUTE west_road back=true`, `BAZAAR_ROUTE west_pad back=true`, and `BAZAAR_DONE failures=0`.
- **Server road/debug tests:** `cargo test --release --manifest-path backend_v2/Cargo.toml road_portal` → 3 passed; `debug_teleporters_still_allow_town_spoke_travel` → 1 passed. These verify the 10 JSON links, pairwise origin/approach validation, wrong-origin rejection, and retained debug hub travel.
- **Navigation rebake:** `cargo run --release ...` started from the current sources and rebuilt all navigation maps. Log: `desert: updated (215105 surfaces)`; all nine region stamps were refreshed (`backend_v2/maps/*.sha256`). The client uses the same `nav_world.gd` lanes.
- The survey's 20/20 site connectivity and floor checks remain valid; the Bazaar west socket is now connected by the new gate and ramp. The future existing-map sockets (Wetlands east and Graveyard south) remain walkable but unlinked until Cave 2 exists.
- The retained debug portal objects and menus were not removed. An E-key probe at the First City debug portal opened station 108 (`menu=true, options=9`), and the server debug-travel test passes. The legacy `tests/test_travel.gd` label-click route is intercepted by the pre-existing combat-inspect left-click branch in `town_services.gd` (that branch predates the road-portal work); the debug portals remain reachable through the E-key menu and the server travel path.

Files in this folder:

- `portal_plan_overview.png` — annotated world overview (now shows the implemented west gate/link).
- `sites.json` — coordinates, floor heights, approaches, linked targets.
- `final_sites.py` — height/navmesh query for the final sites.
- `nav_components.py` — connectivity check against the retained debug teleporters.
- `check_candidates.py` — original candidate reconnaissance.
- `road_survey.md` — this report.
- `backend_v2/src/content/road_portals.rs`, `data/road_portals.json` — shared link/portal source.
- `scripts/road_portal.gd`, `scripts/road_portals.gd`, `scripts/bazaar_west_gate.gd` — client prefab, manager, and west gate geometry.
- `tests/test_road_portals.gd`, `tests/test_bazaar_west_link.gd` — direct-click and west-gate regression tests.

Road sources used: `scripts/city_gates.gd`; `tools/sobioor_fields.py`; `tools/pines.py`; `tools/graveyard_fields.py`; `tools/town_outskirts.py`; `scripts/town_outskirts.gd`; `tools/build_ashkari.py` and `tests/test_bazaar_routes.gd`; `assets/worlds/wetlands/marsh.png` with `scripts/wetland_spans.gd`; `data/sky_spans.json` with `scripts/bridge_placement.gd`. The west gate cut was measured against `mmo_desert_town.glb` (`SM_rampart` west face at x=-52.0, inner face about x=-50.98) and the Bazaar route test.
