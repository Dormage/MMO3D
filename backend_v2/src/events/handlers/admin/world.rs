//! Dashboard map editor reads and writes.

use std::collections::BTreeMap;

use anyhow::Result;
use serde_json::{Value, json};

use crate::events::admin::{AdminFailure, AdminReply};
use crate::events::event::Phase;
use crate::events::{CombatEvent, Event, GatheringEvent};
use crate::game::models::npc::Draft as NpcDraft;
use crate::game::models::world_edit::WorldEditError;
use crate::game::services::gathering::GatheringLayoutDraft;
use crate::game::services::population::MonsterLayoutDraft;
use crate::sim::state::Sim;

fn finish(reply: AdminReply, result: Result<Value, WorldEditError>) {
    let value = match result {
        Ok(value) => Ok(value),
        Err(WorldEditError::Invalid(message)) => Err(AdminFailure::invalid(message)),
        Err(WorldEditError::Io(error)) => {
            eprintln!("[admin] world editor write failed: {error}");
            Err(AdminFailure::internal("dashboard request failed"))
        }
    };
    let _ = reply.send(value);
}

fn internal(reply: AdminReply, context: &str, error: impl std::fmt::Display) {
    eprintln!("[admin] {context}: {error}");
    let _ = reply.send(Err(AdminFailure::internal("dashboard request failed")));
}

pub(super) fn regions(sim: &mut Sim, reply: AdminReply) -> Result<Vec<Event>> {
    let _ = reply.send(Ok(json!(sim.monsters.editor_regions())));
    Ok(Vec::new())
}

pub(super) fn map(sim: &mut Sim, region: String, reply: AdminReply) -> Result<Vec<Event>> {
    let Some(map) = sim.world.map(&region) else {
        let _ = reply.send(Err(AdminFailure::invalid("Unknown map")));
        return Ok(Vec::new());
    };
    let mut monster_names = BTreeMap::new();
    for (key, model) in sim.catalogs.monsters.models() {
        monster_names.insert(key.clone(), model.name.clone());
    }
    let cells: Vec<Value> = map
        .walkable_surfaces()
        .into_iter()
        .map(|point| {
            let kind = if sim.monsters.permits_spawn(&region, map, point) {
                1
            } else if sim.gathering.original_site(&region, point) {
                2
            } else {
                0
            };
            json!([point.x, point.y, point.height, kind])
        })
        .collect();
    let layout = sim.monsters.editor_layout(&region).unwrap_or(Value::Null);
    let resources = sim.gathering.editor_layout(&region).unwrap_or(Value::Null);
    let npcs = sim
        .world
        .npcs(&region)
        .map(|layout| serde_json::to_value(layout.editor()).unwrap_or(Value::Null))
        .unwrap_or(Value::Null);
    let value = json!({
        "monsterNames": monster_names,
        "region": region,
        "step": map.cell_millimetres(),
        "cells": cells,
        "layout": layout,
        "resources": resources,
        "npcs": npcs,
    });
    let _ = reply.send(Ok(value));
    Ok(Vec::new())
}

pub(super) fn save(
    sim: &mut Sim,
    region: String,
    draft: MonsterLayoutDraft,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let outcome = sim.monsters.save_layout(&sim.world, &region, draft);
    let ok = outcome.is_ok();
    finish(reply, outcome);
    if ok {
        return Ok(vec![Event::Combat(CombatEvent::MonsterPopulationDue {
            region,
        })]);
    }
    Ok(Vec::new())
}

pub(super) fn resources(
    sim: &mut Sim,
    region: String,
    draft: GatheringLayoutDraft,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let outcome = sim
        .gathering
        .save_layout(&region, draft, &sim.world, &sim.monsters);
    let ok = outcome.is_ok();
    finish(reply, outcome);
    if ok {
        let tick = sim.tick;
        return Ok(vec![Event::Scheduled {
            at: tick,
            phase: Phase::Simulation,
            event: Box::new(Event::Gathering(GatheringEvent::Respawn { tick: tick + 1 })),
        }]);
    }
    Ok(Vec::new())
}

pub(super) fn npcs(
    sim: &mut Sim,
    region: String,
    draft: NpcDraft,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let outcome = sim.world.save_npcs(&region, draft);
    match outcome {
        Ok(editor) => {
            let value = serde_json::to_value(editor).unwrap_or(Value::Null);
            let _ = reply.send(Ok(value));
        }
        Err(error) => {
            let message = error.to_string();
            if is_npc_validation(&message) {
                let _ = reply.send(Err(AdminFailure::invalid(message)));
            } else {
                internal(reply, "saving NPC layout", error);
            }
        }
    }
    Ok(Vec::new())
}

fn is_npc_validation(message: &str) -> bool {
    matches!(
        message,
        "NPCs changed. Reload the map."
            | "Missing NPCs."
            | "Limit per region is 160 NPCs."
            | "Invalid or duplicate NPC identity."
            | "Invalid NPC transform."
            | "Place NPCs on unambiguous walkable ground."
            | "Keep NPCs at least 1 m apart."
            | "NPC file changed externally. Restart and reload."
    )
}
