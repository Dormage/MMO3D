//! Publishes the dashboard's live player and monster rows every 20 ticks.
//!
//! This mirrors Java `MovementDispatcher.publishDashboardState`. The rows are
//! copied out of simulation state so HTTP handlers can read them while the
//! loop keeps running.

use std::collections::HashMap;

use serde_json::{Map, Value, json};

use crate::content::regions;
use crate::game::models::nav::Point;
use crate::sim::state::Sim;

/// Strip the fields that only `/api/character` needs. The dashboard polls
/// `/api/players` every three seconds, and its table never reads inventory,
/// equipment, or stats. Full live detail stays in `characters` for the
/// selected character view.
fn summary(row: Value) -> Value {
    let Value::Object(mut object) = row else {
        return row;
    };
    object.remove("inventory");
    object.remove("equipment");
    object.remove("stats");
    Value::Object(object)
}

pub(crate) fn publish(sim: &Sim, tick: u64) {
    let mut players = Vec::new();
    let mut characters = HashMap::new();
    for session in sim.sessions.values() {
        let Some(snapshot) = sim.world.snapshot(session.character_id) else {
            continue;
        };
        let Point { x, y, height } = snapshot.position;
        let inventory = sim.inventories.get(&session.character_id);
        let state = inventory
            .and_then(|inventory| serde_json::to_value(&inventory.bag).ok())
            .unwrap_or_else(|| json!({}));
        let equipment = inventory
            .and_then(|inventory| serde_json::to_value(inventory.bag.equipment()).ok())
            .unwrap_or_else(|| json!({}));
        let hero = sim.heroes.get(&session.character_id);
        let stats = hero
            .map(|hero| serde_json::to_value(&hero.stats).unwrap_or_else(|_| json!({})))
            .unwrap_or_else(|| json!({}));
        let (hp, max_hp) = match sim.combat.actor(session.character_id) {
            Some(actor) => (json!(actor.hp), json!(actor.max_hp())),
            None => match hero {
                Some(hero) => (json!(hero.unit.hp), json!(hero.unit.max)),
                None => (json!(0), json!(0)),
            },
        };
        let gold = state.get("gold").cloned().unwrap_or_else(|| json!(0));
        let bank_gold = state.get("bank_gold").cloned().unwrap_or_else(|| json!(0));
        let mut row = Map::new();
        row.insert("character_id".to_string(), json!(session.character_id));
        row.insert("account_id".to_string(), json!(session.account_id));
        row.insert("username".to_string(), json!(session.username));
        row.insert("name".to_string(), json!(session.character_name));
        row.insert("region".to_string(), json!(session.region));
        row.insert("x".to_string(), json!(f64::from(x) / 1000.0));
        row.insert("z".to_string(), json!(f64::from(y) / 1000.0));
        row.insert("height".to_string(), json!(f64::from(height) / 1000.0));
        row.insert("moving".to_string(), json!(snapshot.moving));
        if session.expires == 0 {
            sim.registry.sample_network(session.conn, &mut row);
        }
        row.insert("movement_owner".to_string(), json!(snapshot.owner.name()));
        row.insert(
            "connection_state".to_string(),
            json!(if session.transferring {
                "travelling"
            } else {
                "in world"
            }),
        );
        row.insert("gold".to_string(), gold);
        row.insert("bank_gold".to_string(), bank_gold);
        row.insert("hp".to_string(), hp);
        row.insert("max_hp".to_string(), max_hp);
        row.insert("inventory".to_string(), state);
        row.insert("equipment".to_string(), equipment);
        row.insert("stats".to_string(), stats);
        row.insert("online".to_string(), json!(true));
        let row = Value::Object(row);
        characters.insert(session.character_id, row.clone());
        players.push(summary(row));
    }

    let mut monsters = Vec::new();
    for actor in sim.combat.actors.values() {
        if !actor.is_monster() || actor.dead {
            continue;
        }
        let Some(point) = actor.point else {
            continue;
        };
        let Some(region) = actor.region.as_deref() else {
            continue;
        };
        monsters.push(json!({
            "region": region,
            "entity_id": actor.id,
            "species": actor.species().unwrap_or(""),
            "x": f64::from(point.x) / 1000.0,
            "z": f64::from(point.y) / 1000.0,
            "height": f64::from(point.height) / 1000.0,
            "target": actor.target.unwrap_or(0),
        }));
    }

    let mut editor_live = HashMap::new();
    for region in sim.monsters.regions() {
        let mut actors = Vec::new();
        for row in &players {
            if row.get("region").and_then(Value::as_str) != Some(region.as_str()) {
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
            if row.get("region").and_then(Value::as_str) != Some(region.as_str()) {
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
        for node in sim.gathering.snapshot(&region) {
            if node.hp <= 0 {
                continue;
            }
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
        editor_live.insert(region, json!({"tick": tick, "actors": actors}));
    }

    let mut npcs = Vec::new();
    for region in regions::ALL {
        let Some(layout) = sim.world.npcs(region) else {
            continue;
        };
        for row in layout.rows() {
            npcs.push(json!({
                "region": region,
                "id": row.id,
                "label": layout.label(row.id),
            }));
        }
    }

    sim.live
        .publish(tick, players, monsters, characters, npcs, editor_live);
}

#[cfg(test)]
mod tests {
    use super::summary;
    use serde_json::json;

    #[test]
    fn player_summary_keeps_the_polled_fields_and_drops_character_detail() {
        let row = json!({
            "character_id": 7,
            "region": "town",
            "inventory": {"gold": 12},
            "equipment": [{"slot": "weapon"}],
            "stats": {"attack": 4},
        });
        assert_eq!(summary(row), json!({"character_id": 7, "region": "town"}));
    }
}
