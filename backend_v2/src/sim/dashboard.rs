//! Owned dashboard snapshot.
//!
//! The simulation thread copies the fields the dashboard needs into these
//! plain structs. The dashboard worker serializes the bag and stats JSON and
//! assembles the row shapes, so the simulation loop never runs serde on
//! character detail.

use std::collections::{BTreeMap, HashMap};

use serde_json::{Map, Value, json};

use crate::game::models::inventory::Bag;
use crate::game::services::gathering::GatheringState;

pub struct DashboardInput {
    pub tick: u64,
    pub players: Vec<PlayerInput>,
    pub monsters: Vec<MonsterInput>,
    pub regions: Vec<RegionInput>,
    pub npcs: Vec<NpcInput>,
}

pub struct PlayerInput {
    pub character_id: i64,
    pub account_id: i64,
    pub username: String,
    pub name: String,
    pub region: String,
    pub x: f64,
    pub z: f64,
    pub height: f64,
    pub moving: bool,
    /// What the player is busy with, in plain words.
    pub doing: String,
    pub network: Map<String, Value>,
    pub movement_owner: &'static str,
    pub connection_state: &'static str,
    pub gold: i64,
    pub bank_gold: i64,
    pub hp: i32,
    pub max_hp: i32,
    pub detail: Option<PlayerDetail>,
}

pub struct PlayerDetail {
    pub bag: Bag,
    pub stats: BTreeMap<String, i32>,
}

pub struct MonsterInput {
    pub region: String,
    pub entity_id: i64,
    pub species: String,
    pub x: f64,
    pub z: f64,
    pub height: f64,
    pub target: i64,
}

pub struct RegionInput {
    pub region: String,
    pub nodes: Vec<GatheringState>,
}

pub struct NpcInput {
    pub region: &'static str,
    pub id: i32,
    pub label: String,
}

pub struct DashboardRows {
    pub players: Vec<Value>,
    pub monsters: Vec<Value>,
    pub characters: HashMap<i64, Value>,
    pub npcs: Vec<Value>,
    pub editor_live: HashMap<String, Value>,
}

impl DashboardInput {
    pub fn build(self) -> DashboardRows {
        let DashboardInput {
            tick,
            players: player_inputs,
            monsters: monster_inputs,
            regions,
            npcs: npc_inputs,
        } = self;

        let mut players = Vec::with_capacity(player_inputs.len());
        let mut characters = HashMap::with_capacity(player_inputs.len());
        for player in player_inputs {
            let PlayerInput {
                character_id,
                account_id,
                username,
                name,
                region,
                x,
                z,
                height,
                moving,
                doing,
                network,
                movement_owner,
                connection_state,
                gold,
                bank_gold,
                hp,
                max_hp,
                detail,
            } = player;
            let mut row = Map::new();
            row.insert("character_id".to_string(), json!(character_id));
            row.insert("account_id".to_string(), json!(account_id));
            row.insert("username".to_string(), json!(username));
            row.insert("name".to_string(), json!(name));
            row.insert("region".to_string(), json!(region));
            row.insert("x".to_string(), json!(x));
            row.insert("z".to_string(), json!(z));
            row.insert("height".to_string(), json!(height));
            row.insert("moving".to_string(), json!(moving));
            row.insert("doing".to_string(), json!(doing));
            row.extend(network);
            row.insert("movement_owner".to_string(), json!(movement_owner));
            row.insert("connection_state".to_string(), json!(connection_state));
            row.insert("gold".to_string(), json!(gold));
            row.insert("bank_gold".to_string(), json!(bank_gold));
            row.insert("hp".to_string(), json!(hp));
            row.insert("max_hp".to_string(), json!(max_hp));
            row.insert("online".to_string(), json!(true));
            let summary = Value::Object(row.clone());
            if let Some(detail) = detail {
                let inventory = serde_json::to_value(&detail.bag).unwrap_or_else(|_| json!({}));
                let equipment =
                    serde_json::to_value(detail.bag.equipment()).unwrap_or_else(|_| json!({}));
                let stats = serde_json::to_value(&detail.stats).unwrap_or_else(|_| json!({}));
                row.insert("inventory".to_string(), inventory);
                row.insert("equipment".to_string(), equipment);
                row.insert("stats".to_string(), stats);
                characters.insert(character_id, Value::Object(row));
            } else {
                characters.insert(character_id, summary.clone());
            }
            players.push(summary);
        }

        let monsters: Vec<Value> = monster_inputs
            .into_iter()
            .map(|monster| {
                json!({
                    "region": monster.region,
                    "entity_id": monster.entity_id,
                    "species": monster.species,
                    "x": monster.x,
                    "z": monster.z,
                    "height": monster.height,
                    "target": monster.target,
                })
            })
            .collect();

        let mut editor_live = HashMap::with_capacity(regions.len());
        for region in regions {
            let mut actors = Vec::new();
            for row in &players {
                if row.get("region").and_then(Value::as_str) != Some(region.region.as_str()) {
                    continue;
                }
                actors.push(json!({
                    "kind": "player",
                    "id": row.get("character_id").cloned().unwrap_or(Value::Null),
                    "name": row.get("name").cloned().unwrap_or(Value::Null),
                    "x": row.get("x").cloned().unwrap_or(Value::Null),
                    "z": row.get("z").cloned().unwrap_or(Value::Null),
                    "height": row.get("height").cloned().unwrap_or(Value::Null),
                }));
            }
            for row in &monsters {
                if row.get("region").and_then(Value::as_str) != Some(region.region.as_str()) {
                    continue;
                }
                actors.push(json!({
                    "kind": "monster",
                    "id": row.get("entity_id").cloned().unwrap_or(Value::Null),
                    "species": row.get("species").cloned().unwrap_or(Value::Null),
                    "x": row.get("x").cloned().unwrap_or(Value::Null),
                    "z": row.get("z").cloned().unwrap_or(Value::Null),
                    "height": row.get("height").cloned().unwrap_or(Value::Null),
                    "target": row.get("target").cloned().unwrap_or(Value::Null),
                }));
            }
            for node in region.nodes {
                actors.push(json!({
                    "kind": "resource",
                    "id": node.id,
                    "species": node.kind,
                    "hp": node.hp,
                    "x": f64::from(node.coords[0]) / 1000.0,
                    "z": f64::from(node.coords[2]) / 1000.0,
                    "height": f64::from(node.coords[1]) / 1000.0,
                }));
            }
            editor_live.insert(region.region, json!({"tick": tick, "actors": actors}));
        }

        let npcs = npc_inputs
            .into_iter()
            .map(|npc| {
                json!({
                    "region": npc.region,
                    "id": npc.id,
                    "label": npc.label,
                })
            })
            .collect();

        DashboardRows {
            players,
            monsters,
            characters,
            npcs,
            editor_live,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn player(detail: Option<PlayerDetail>) -> PlayerInput {
        PlayerInput {
            character_id: 7,
            account_id: 3,
            username: "tester".to_string(),
            name: "Tester".to_string(),
            region: "town".to_string(),
            x: 1.5,
            z: 2.5,
            height: 0.0,
            moving: false,
            doing: "standing".to_string(),
            network: Map::new(),
            movement_owner: "MANUAL",
            connection_state: "in world",
            gold: 12,
            bank_gold: 4,
            hp: 90,
            max_hp: 100,
            detail,
        }
    }

    #[test]
    fn player_summary_omits_character_detail() {
        let rows = DashboardInput {
            tick: 20,
            players: vec![player(Some(PlayerDetail {
                bag: Bag::default(),
                stats: BTreeMap::from([("attack".to_string(), 4)]),
            }))],
            monsters: Vec::new(),
            regions: Vec::new(),
            npcs: Vec::new(),
        }
        .build();

        assert_eq!(rows.players.len(), 1);
        assert!(rows.players[0].get("inventory").is_none());
        assert!(rows.players[0].get("equipment").is_none());
        assert!(rows.players[0].get("stats").is_none());
        let character = rows.characters.get(&7).expect("online character row");
        assert!(character.get("inventory").is_some());
        assert!(character.get("equipment").is_some());
        assert_eq!(character["stats"]["attack"], json!(4));
    }

    #[test]
    fn unwatched_character_stays_online_without_detail() {
        let rows = DashboardInput {
            tick: 20,
            players: vec![player(None)],
            monsters: Vec::new(),
            regions: Vec::new(),
            npcs: Vec::new(),
        }
        .build();

        let character = rows.characters.get(&7).expect("online character row");
        assert_eq!(character["online"], json!(true));
        assert!(character.get("inventory").is_none());
        assert_eq!(rows.players[0]["online"], json!(true));
    }
}
