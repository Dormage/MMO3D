//! The Bots page, and the orders the bot program picks up.

use std::collections::HashMap;
use std::sync::{Arc, Mutex};

use axum::body::Bytes;
use axum::extract::State;
use axum::http::{HeaderMap, Method, StatusCode, header};
use axum::response::Response;
use serde::Deserialize;
use serde_json::{Value, json};

use super::{AdminState, json_response, method_not_allowed};
use crate::clock;
use crate::storage::bots::{MAX_GOLD, NewGroup, TOTAL};

/// The program asks for orders every few seconds. Silence means it is gone.
const SILENCE_MS: i64 = 10_000;
/// Bot types with their names on the page.
const KINDS: [(&str, &str); 5] = [
    ("wood", "Woodcutter"),
    ("ore", "Miner"),
    (HUNTER, "Essence hunter"),
    (CRAFTER, "Crafter"),
    (TRADER, "Trader"),
];
const HUNTER: &str = "essence";
const CRAFTER: &str = "craft";
const TRADER: &str = "trade";
/// Maps without a travel gate to town.
const CUT_OFF: [&str; 2] = ["dragon_lair", "cave2"];
/// The town every player starts in. Always offered as a home.
const FIRST_TOWN: &str = "town";
const AUCTIONEER: (i64, &str) = (104, "auctioneer");
/// Sells the tools of woodcutters and miners.
const BLACKSMITH: (i64, &str) = (107, "blacksmith");

/// What the bot program said last.
#[derive(Default)]
pub struct Program {
    seen_ms: i64,
    activity: HashMap<String, String>,
}

pub type SharedProgram = Arc<Mutex<Program>>;

fn failed(error: anyhow::Error) -> Response {
    eprintln!("[admin] bots: {error:#}");
    json_response(
        StatusCode::INTERNAL_SERVER_ERROR,
        json!({"error": "Dashboard request failed."}),
    )
}

fn refused(message: &str) -> Response {
    json_response(StatusCode::BAD_REQUEST, json!({"error": message}))
}

/// What each bot says it is doing. Empty while the program is gone.
pub(super) fn activity(state: &AdminState) -> HashMap<String, String> {
    let program = state.bot_program.lock().unwrap();
    if clock::now_ms() - program.seen_ms < SILENCE_MS {
        program.activity.clone()
    } else {
        HashMap::new()
    }
}

/// Maps where a bot of this kind finds work.
fn maps(state: &AdminState, kind: &str) -> anyhow::Result<Vec<String>> {
    if kind == HUNTER {
        return Ok(hunting_grounds(&state.live.monsters()));
    }
    if kind == CRAFTER || kind == TRADER {
        // Crafters work at home, and traders buy there.
        return Ok(homes(&state.live.npcs(), kind));
    }
    Ok(crate::content::regions::ALL
        .iter()
        .filter(|region| {
            let name = format!("{region}-resources.json");
            has_resource(&state.config.world_edits_dir.join(name), kind)
        })
        .map(|region| region.to_string())
        .collect())
}

/// The services a bot of this kind visits at home. Any one of each group of
/// refineries would do, but every bot has its own favourite.
fn needs(kind: &str) -> Vec<(i64, &'static str)> {
    let refineries: [(i64, &str); 3] = match kind {
        "wood" => [
            (109, "sawmill I"),
            (110, "sawmill II"),
            (111, "sawmill III"),
        ],
        "ore" => [
            (112, "smelter I"),
            (113, "smelter II"),
            (114, "smelter III"),
        ],
        HUNTER => [
            (115, "essence refiner I"),
            (116, "essence refiner II"),
            (117, "essence refiner III"),
        ],
        TRADER => return vec![AUCTIONEER],
        _ => return vec![AUCTIONEER, (102, "crafting bench")],
    };
    let tools = (kind != HUNTER).then_some(BLACKSMITH);
    std::iter::once(AUCTIONEER)
        .chain(tools)
        .chain(refineries)
        .collect()
}

fn placed(npcs: &[Value], region: &str, service: i64) -> bool {
    npcs.iter()
        .any(|npc| npc["region"] == region && npc["id"] == service)
}

/// Services this kind of bot would look for in vain.
fn missing(npcs: &[Value], region: &str, kind: &str) -> Vec<&'static str> {
    needs(kind)
        .into_iter()
        .filter(|(service, _)| !placed(npcs, region, *service))
        .map(|(_, name)| name)
        .collect()
}

/// Maps that have some of the services. The page tells which ones are missing.
fn homes(npcs: &[Value], kind: &str) -> Vec<String> {
    crate::content::regions::ALL
        .iter()
        .filter(|region| !CUT_OFF.contains(region))
        .filter(|region| {
            **region == FIRST_TOWN
                || needs(kind)
                    .iter()
                    .any(|(service, _)| placed(npcs, region, *service))
        })
        .map(|region| region.to_string())
        .collect()
}

/// Maps start without trees and ore. What the panel placed is in this file.
fn has_resource(layout: &std::path::Path, kind: &str) -> bool {
    std::fs::read_to_string(layout)
        .ok()
        .and_then(|text| serde_json::from_str::<Value>(&text).ok())
        .is_some_and(|layout| {
            let areas = layout["areas"].as_array().map_or(&[][..], Vec::as_slice);
            let drawn = areas.iter().filter(|area| area["species"] == kind);
            drawn
                .map(|area| &area["count"])
                .chain([&layout["settings"][kind]["count"]])
                .any(|count| count.as_i64() > Some(0))
        })
}

/// Maps with monsters on them right now, not counting treasure chests.
fn hunting_grounds(monsters: &[Value]) -> Vec<String> {
    crate::content::regions::ALL
        .iter()
        .filter(|region| !CUT_OFF.contains(region))
        .filter(|region| {
            monsters.iter().any(|monster| {
                monster["region"] == **region
                    && monster["species"].as_str().is_some_and(|species| {
                        !crate::game::services::population::is_chest(species)
                    })
            })
        })
        .map(|region| region.to_string())
        .collect()
}

/// `GET /api/bots`: everything the page shows.
pub(super) async fn overview(State(state): State<AdminState>, method: Method) -> Response {
    if method != Method::GET {
        return method_not_allowed();
    }
    super::demand_live(&state).await;
    describe(&state).unwrap_or_else(failed)
}

fn describe(state: &AdminState) -> anyhow::Result<Response> {
    let live: HashMap<String, Value> = state
        .live
        .players()
        .into_iter()
        .filter_map(|row| Some((row.get("username")?.as_str()?.to_lowercase(), row)))
        .collect();
    let saved: HashMap<String, i64> = state
        .store
        .dashboard_characters()?
        .into_iter()
        .filter(|row| row["role"] == crate::storage::store::BOT)
        .filter_map(|row| {
            Some((
                row["username"].as_str()?.to_lowercase(),
                row["gold"].as_i64()?,
            ))
        })
        .collect();
    let npcs = state.live.npcs();
    let program = state.bot_program.lock().unwrap();
    let connected = clock::now_ms() - program.seen_ms < SILENCE_MS;
    let groups: Vec<Value> = state
        .store
        .bot_groups()?
        .into_iter()
        .map(|group| {
            let bots: Vec<Value> = group
                .names
                .iter()
                .map(|name| {
                    let key = name.to_lowercase();
                    let row = live.get(&key);
                    json!({
                        "name": name,
                        "online": row.is_some(),
                        "region": row.and_then(|row| row.get("region")),
                        "gold": row.and_then(|row| row["gold"].as_i64()).or(saved.get(&key).copied()),
                        "activity": program.activity.get(name).filter(|_| connected),
                    })
                })
                .collect();
            json!({
                "id": group.id,
                "kind": group.kind,
                "region": group.region,
                "home": group.home,
                "running": group.running,
                "missing": missing(&npcs, &group.home, &group.kind),
                "bots": bots,
            })
        })
        .collect();
    let kinds = KINDS
        .iter()
        .map(|(kind, name)| {
            let homes: Vec<Value> = homes(&npcs, kind)
                .into_iter()
                .map(|home| json!({"map": home, "missing": missing(&npcs, &home, kind)}))
                .collect();
            Ok(json!({"key": kind, "name": name, "maps": maps(state, kind)?, "homes": homes}))
        })
        .collect::<anyhow::Result<Vec<_>>>()?;
    Ok(json_response(
        StatusCode::OK,
        json!({
            "enabled": state.bot_key.is_some(),
            "connected": connected,
            "perMap": state.store.bot_limit()?,
            "total": TOTAL,
            "maxGold": MAX_GOLD,
            "kinds": kinds,
            "groups": groups,
        }),
    ))
}

#[derive(Deserialize)]
#[serde(tag = "action", rename_all = "camelCase")]
enum Change {
    Create {
        kind: String,
        region: String,
        home: String,
        size: i64,
        gold: i64,
    },
    Run {
        group: i64,
        running: bool,
    },
    StopAll,
    Remove {
        group: i64,
    },
    #[serde(rename_all = "camelCase")]
    Limit {
        per_map: i64,
    },
}

/// `POST /api/bots/change`: one change from the page.
pub(super) async fn change(
    State(state): State<AdminState>,
    method: Method,
    body: Bytes,
) -> Response {
    if method != Method::POST {
        return method_not_allowed();
    }
    let Ok(change) = serde_json::from_slice(&body) else {
        return refused("Fill in every field.");
    };
    super::demand_live(&state).await;
    match apply(&state, change) {
        Ok(Ok(message)) => json_response(StatusCode::OK, json!({"message": message})),
        Ok(Err(message)) => refused(&message),
        Err(error) => failed(error),
    }
}

fn apply(state: &AdminState, change: Change) -> anyhow::Result<Result<String, String>> {
    let gone = || Err("That group no longer exists.".to_string());
    Ok(match change {
        Change::Create {
            kind,
            region,
            home,
            size,
            gold,
        } => {
            let npcs = state.live.npcs();
            if !KINDS.iter().any(|(known, _)| *known == kind)
                || !homes(&npcs, &kind).contains(&home)
                || !maps(state, &kind)?.contains(&region)
            {
                return Ok(Err(
                    "Choose a type, map and home town from the lists.".to_string()
                ));
            }
            let missing = missing(&npcs, &home, &kind);
            if matches!(kind.as_str(), CRAFTER | TRADER) && region != home {
                Err("Crafters and traders work in their home town.".to_string())
            } else if !missing.is_empty() {
                Err(format!(
                    "The home town has no {}. Place them in the Map editor first.",
                    missing.join(", ")
                ))
            } else if !(1..=TOTAL).contains(&size) {
                Err(format!("Choose 1 to {TOTAL} bots."))
            } else if !(0..=MAX_GOLD).contains(&gold) {
                Err(format!("Choose 0 to {MAX_GOLD} starting gold."))
            } else {
                state
                    .store
                    .create_bot_group(&NewGroup {
                        kind: &kind,
                        region: &region,
                        home: &home,
                        size,
                        gold,
                    })?
                    .map(|_| "Group created. The bots join over the next half minute.".to_string())
            }
        }
        Change::Run { group, running } => {
            if state.store.run_bots(Some(group), running)? == 0 {
                gone()
            } else if running {
                Ok("Group started.".to_string())
            } else {
                Ok("Group stopped.".to_string())
            }
        }
        Change::StopAll => {
            state.store.run_bots(None, false)?;
            Ok("All bots are stopping.".to_string())
        }
        Change::Remove { group } => {
            if state.store.remove_bot_group(group)? {
                Ok("Group removed.".to_string())
            } else {
                gone()
            }
        }
        Change::Limit { per_map } => {
            if (0..=TOTAL).contains(&per_map) {
                state.store.set_bot_limit(per_map)?;
                Ok("Limit saved. Existing groups stay as they are.".to_string())
            } else {
                Err(format!("Choose a limit from 0 to {TOTAL}."))
            }
        }
    })
}

/// `POST /api/bots/sync`: the bot program reports what each bot is doing and
/// gets the list of bots that should be playing.
pub(super) async fn sync(
    State(state): State<AdminState>,
    method: Method,
    headers: HeaderMap,
    body: Bytes,
) -> Response {
    if method != Method::POST {
        return method_not_allowed();
    }
    let given = headers
        .get(header::AUTHORIZATION)
        .and_then(|value| value.to_str().ok())
        .and_then(|value| value.strip_prefix("Bearer "))
        .unwrap_or("");
    let known = state
        .bot_key
        .as_ref()
        .is_some_and(|key| crate::security::constant_time_equals(key.as_bytes(), given.as_bytes()));
    if !known {
        return json_response(StatusCode::FORBIDDEN, json!({"error": "Wrong bot key."}));
    }
    let Ok(activity) = serde_json::from_slice(&body) else {
        return refused("Invalid report.");
    };
    *state.bot_program.lock().unwrap() = Program {
        seen_ms: clock::now_ms(),
        activity,
    };
    match state.store.bot_groups() {
        Ok(groups) => {
            let bots: Vec<Value> = groups
                .iter()
                .filter(|group| group.running)
                .flat_map(|group| {
                    group.names.iter().map(|name| {
                        json!({
                            "name": name,
                            "kind": group.kind,
                            "region": group.region,
                            "home": group.home,
                        })
                    })
                })
                .collect();
            json_response(StatusCode::OK, json!({"bots": bots}))
        }
        Err(error) => failed(error),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hunters_go_where_monsters_are() {
        let monster = |region: &str, species: &str| json!({"region": region, "species": species});
        let found = hunting_grounds(&[
            monster("wetlands", "cinder_eye"),
            monster("island", "chest_t2"),
            monster("cave2", "cinderclasp"),
            monster("wetlands", "bilewraith"),
        ]);
        assert_eq!(found, ["wetlands"]);
    }

    #[test]
    fn homes_need_their_services() {
        let npc = |region: &str, id: i64| json!({"region": region, "id": id});
        let mut npcs: Vec<Value> = [102, 109, 110, 111].map(|id| npc("desert", id)).to_vec();
        npcs.push(npc("town", 118));
        // The first town is offered to explain what it lacks.
        assert_eq!(homes(&npcs, "wood"), ["town", "desert"]);
        assert_eq!(
            missing(&npcs, "desert", "wood"),
            ["auctioneer", "blacksmith"]
        );
        assert_eq!(
            missing(&npcs, "town", CRAFTER),
            ["auctioneer", "crafting bench"]
        );
        npcs.push(npc("desert", 104));
        assert!(missing(&npcs, "desert", CRAFTER).is_empty());
        assert!(missing(&npcs, "desert", TRADER).is_empty());
        assert_eq!(missing(&npcs, "desert", "wood"), ["blacksmith"]);
        npcs.push(npc("desert", 107));
        assert!(missing(&npcs, "desert", "wood").is_empty());
        assert_eq!(missing(&npcs, "desert", "ore").len(), 3);
    }

    #[test]
    fn gatherers_go_where_the_panel_placed_resources() {
        let folder = tempfile::tempdir().unwrap();
        let file = folder.path().join("town-resources.json");
        assert!(!has_resource(&file, "wood"));
        let layout = json!({"settings": {"wood": {"count": 3}, "ore": {"count": 0}}});
        std::fs::write(&file, layout.to_string()).unwrap();
        assert!(has_resource(&file, "wood"));
        assert!(!has_resource(&file, "ore"));
        let areas = json!([{"species": "ore", "count": 30}, {"species": "wood", "count": 0}]);
        let layout = json!({"settings": {"ore": {"count": 0}}, "areas": areas});
        std::fs::write(&file, layout.to_string()).unwrap();
        assert!(has_resource(&file, "ore"));
        assert!(!has_resource(&file, "wood"));
    }
}
