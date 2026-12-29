//! Dashboard map editor reads and writes.

use std::collections::BTreeMap;

use anyhow::Result;
use serde_json::{Value, json};

use crate::events::admin::{AdminFailure, AdminReply};
use crate::events::event::Phase;
use crate::events::{CombatEvent, Event, GatheringEvent};
use crate::game::models::music::MusicDraft;
use crate::game::models::nav::Point;
use crate::game::models::npc::Draft as NpcDraft;
use crate::game::models::safe_zone::{SafeDraft, SafeLayout};
use crate::game::models::teleport::TeleportDraft;
use crate::game::models::world_edit::WorldEditError;
use crate::game::services::gathering::GatheringLayoutDraft;
use crate::game::services::population::{self, MonsterLayoutDraft, SpawnChange};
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
        "roster": crate::game::services::monster_gear::labels(sim),
        "region": region,
        "step": map.cell_millimetres(),
        "cells": cells,
        "layout": layout,
        "resources": resources,
        "npcs": npcs,
        "safe": sim.world.safe_layout(&region).map(SafeLayout::editor),
        "teleports": sim.world.teleports().editor(),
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

pub(super) fn spawns(sim: &mut Sim, reply: AdminReply) -> Result<Vec<Event>> {
    finish(reply, Ok(sim.monsters.spawn_summary()));
    Ok(Vec::new())
}

/// New numbers for one spawn polygon, from the Monsters page.
pub(super) fn change_spawns(
    sim: &mut Sim,
    change: SpawnChange,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let saved = sim
        .monsters
        .resized(&sim.world, &change)
        .and_then(|draft| sim.monsters.save_layout(&sim.world, &change.region, draft));
    let ok = saved.is_ok();
    finish(reply, saved.map(|_| sim.monsters.spawn_summary()));
    if !ok {
        return Ok(Vec::new());
    }
    Ok(vec![Event::Combat(CombatEvent::MonsterPopulationDue {
        region: change.region,
    })])
}

pub(super) fn safe(
    sim: &mut Sim,
    region: String,
    draft: SafeDraft,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let outcome = save_safe(sim, &region, draft);
    let ok = outcome.is_ok();
    finish(reply, outcome);
    if !ok {
        return Ok(Vec::new());
    }
    Ok(clear_safe_ground(sim, region))
}

/// Take monsters off ground that just became safe. They come back elsewhere.
fn clear_safe_ground(sim: &mut Sim, region: String) -> Vec<Event> {
    let safe =
        |point: Option<Point>| point.is_some_and(|point| sim.world.in_safe_zone(&region, point));
    let caught: Vec<i64> = sim
        .combat
        .actors
        .values()
        .filter(|actor| {
            actor.is_monster()
                && actor.arena_match.is_none()
                && actor.region.as_deref() == Some(region.as_str())
                && !actor.species().is_some_and(population::is_chest)
                && (safe(actor.point) || safe(actor.home))
        })
        .map(|actor| actor.id)
        .collect();
    let mut events = Vec::new();
    for actor in caught {
        sim.monsters.evict(&region, actor);
        events.push(Event::Combat(CombatEvent::MonsterRemove { actor }));
    }
    if !events.is_empty() {
        events.push(Event::Combat(CombatEvent::MonsterPopulationDue { region }));
    }
    events
}

fn save_safe(sim: &mut Sim, region: &str, draft: SafeDraft) -> Result<Value, WorldEditError> {
    if let Some(layout) = sim.world.safe_layout(region) {
        layout.validate(&draft)?;
    }
    if let Some(message) = sim.monsters.safe_conflict(region, &draft.areas) {
        return Err(WorldEditError::invalid(message));
    }
    sim.world.save_safe_zones(region, draft)?;
    Ok(sim
        .world
        .safe_layout(region)
        .map_or(Value::Null, SafeLayout::editor))
}

pub(super) fn music(sim: &mut Sim, reply: AdminReply) -> Result<Vec<Event>> {
    let _ = reply.send(Ok(sim.music.editor()));
    Ok(Vec::new())
}

/// Connected clients get the new order with their next frame.
pub(super) fn save_music(
    sim: &mut Sim,
    draft: MusicDraft,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let outcome = sim.music.save(draft);
    finish(reply, outcome.map(|()| sim.music.editor()));
    Ok(Vec::new())
}

/// Connected clients get the new layout with their next frame.
pub(super) fn teleports(
    sim: &mut Sim,
    draft: TeleportDraft,
    reply: AdminReply,
) -> Result<Vec<Event>> {
    let outcome = sim.world.save_teleports(draft);
    let ok = outcome.is_ok();
    finish(reply, outcome.map(|()| sim.world.teleports().editor()));
    let mut events = Vec::new();
    if ok {
        for region in sim.monsters.regions() {
            let rings = sim.world.teleports().ring_spots(&region);
            sim.monsters.set_rings(&region, rings);
            events.extend(clear_safe_ground(sim, region));
        }
    }
    Ok(events)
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
        let chests = sim.gathering.chests(&region);
        sim.monsters.place_chests(&region, chests);
        return Ok(vec![
            Event::Combat(CombatEvent::MonsterPopulationDue { region }),
            Event::Scheduled {
                at: tick,
                phase: Phase::Simulation,
                event: Box::new(Event::Gathering(GatheringEvent::Respawn { tick: tick + 1 })),
            },
        ]);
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
