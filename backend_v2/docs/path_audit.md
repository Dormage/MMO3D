# Navigation audit follow-up

The original DS4 report is in `.path_audit/report/ALL_MAPS.md`. Its files were left intact. The [regression fixture](../tests/path_audit.csv) lists every accepted route by report ID. Coordinates and lengths are in millimetres. The client column records the original walk.

## Current scenery and manual movement

The audit runs each of the 479 pairs in both directions. It checks every grid edge, the length budget in `after_mm`, every shortcut in the manual movement plan and arrival at the exact destination. A smoothed route must be no longer than its grid route.

- In Graveyard, 13 pairs now use nearby walkable cell centres because the old endpoints were removed. Walk 023 keeps its endpoints and goes around the gravestones. These 14 rows have new distance budgets and blank `before_mm` and `client_walk_mm` fields because the historical measurements used different geometry. The original fixture is available at commit `7ec38b46`. Walk 045 now covers the route around the large tree. The separate clearing test starts 0.5 m east and checks that the original start, the shortcut through the graves and the tree remain blocked.
- In Dragon Lair and Wetlands, local floor probes restore 11 and 3 cells respectively. The probes run after gap filling to avoid expanding into the next row. Each added cell requires ground, capsule clearance and a supported connection to the spawn component. The original walk budgets still apply on both maps.

## Original audit results

I reproduced all 611 original planner outputs and replayed the Godot controller with static map furniture enabled and dynamic actors disabled. All 479 accepted tracks matched before changes. After rebaking, I ran the Rust manual movement planner on all 611 pairs again. None of the 132 rejected candidates got a longer route. I also repeated the client walks on both maps with changed client geometry. All accepted walks still succeeded. These are headless tests with static obstacles.

| Region | Candidates | Accepted | Before (m) | After (m) | Grid minimum | Raw gap > 0.25 m |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| town | 49 | 48 | 180.44 | 70.76 | 30 | 48 |
| island | 203 | 198 | 740.48 | 373.61 | 198 | 197 |
| pines | 173 | 131 | 562.13 | 287.40 | 120 | 118 |
| graveyard | 87 | 45 | 284.20 | 132.10 | 40 | 45 |
| wetlands | 15 | 7 | 27.86 | 10.45 | 6 | 6 |
| desert | 8 | 5 | 12.00 | 6.83 | 4 | 2 |
| ruins2 | 61 | 30 | 80.24 | 36.61 | 29 | 16 |
| sobioor | 2 | 2 | 40.57 | 2.62 | 2 | 2 |
| dragon_lair | 13 | 13 | 85.16 | 71.42 | 13 | 13 |
| **Total** | **611** | **479** | **2013.08** | **991.80** | **442** | **447** |

All 479 accepted routes shortened. Lengths are horizontal distances for the same endpoints. The comparison uses the current ground height at the original start cell. For example, Graveyard's northeast rim had a lower surface under the player. The corrected start is on the rim.

## Reading the numbers

The raw gap column counts only the report's distance condition. It does not check whether the missing patch still exists. The controller stops within 0.32 m horizontally, while the server travels to the destination cell centre. Even a perfect route can exceed that walk by 0.25 m. On a half-metre, eight-direction grid the obstacle-free lower bound is the larger axis displacement plus the smaller displacement times (√2 − 1). The fixture calls this octile distance.

37 routes still exceed that bound. The largest excess is 1.76 m at graveyard-007, where the controller crosses a gap in its own navigation mesh. Of the original missing cells touched by recorded track samples, two cases still have a missing centre, pines-012 and graveyard-001. The latter already takes a shortest grid route. A character can graze a cell without fitting at its centre. No general bypass of clearance checks was added. Free steering and server paths can still differ around corners, railings and slopes.

## Changes and checks

- The exporter uses the player's capsule radius, retries missed floor probes locally, includes polygon boundaries and repairs supported one-cell gaps. It probes the Graveyard rim, low marsh props and bridge rail clearance separately. New seam edges require midpoint support and a swept capsule. Export retains only the spawn component.
- The Rust navigation loader uses bidirectional one-cell diagonal links with matching unique endpoints and a maximum 500 mm rise. The exporter writes these after collision checks. General Recast jumps are excluded. The same neighbor lookup serves pathfinding and movement checks. No network format changed.
- A closer cell behind First City's gate broke direct approaches in three tests. Gate selection now prefers reachable approaches with a clear segment from spawn within the existing interaction range. Existing travel tests are unchanged.
- Four controller approaches per isolated area covered 16 patches. First City's three wall strips resisted all direct probes. Two now have partial server coverage via connected edges. The closed interiors of all eleven Pines buildings remain excluded. Nine generated cottages had inward-facing collision. Adding exterior faces blocked all 36 previously successful entries. Graveyard's clearing and the west Bazaar alley gained ground probes. The Bazaar building named SM_bld_16_west_sw was shortened by 32 cm on the north side to fit a row of grid centres. All 20 and 27 respective patch cells are connected.
- Every previously represented horizontal cell remains present. All exported nodes are reachable from spawn. Height changes greater than 10 cm affected two existing horizontal cells in Graveyard and 63 in Wetlands. Minimap generation reads the Rust maps and preserves the illustrated Dragon Lair.

## Reproduction

From the repository root, run the following with the Rust toolchain and Pillow available.

```sh
cargo test --manifest-path backend_v2/Cargo.toml --release --locked --test path_audit --test manual_walk
cargo test --manifest-path backend_v2/Cargo.toml --release --locked --lib checked_in_stamps_match_current_sources -- --ignored
python3 tools/build_minimaps.py --check
```

With the original audit folder present, replay a candidate set using the following command. Replace town in both arguments for another region. NAV_AUDIT_DIR can point at a staged map directory.

```sh
cargo run --manifest-path backend_v2/Cargo.toml --release --example nav_audit -- town .path_audit/town_validate.json /tmp/town-routes.json
```

Deploy the client geometry and minimaps together with the rebuilt Rust server, navigation maps and stamps. Restart the server to reload its in-memory geography.
