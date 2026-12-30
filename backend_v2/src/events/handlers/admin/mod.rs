//! Routing for dashboard write events.

use anyhow::Result;

use crate::events::Event;
use crate::events::admin::AdminEvent;
use crate::sim::state::Sim;

mod configure_market;
mod create_account;
mod disconnect;
mod edit_gear;
mod edit_item_rules;
mod monster_gear;
mod rename;
mod save_quest;
mod set_role;
mod suspend;
mod tune_market;
mod world;

pub(super) fn handle(sim: &mut Sim, event: AdminEvent) -> Result<Vec<Event>> {
    match event {
        AdminEvent::CreateAccount {
            username,
            password,
            character_name,
            reply,
        } => create_account::handle(sim, username, password, character_name, reply),
        AdminEvent::SetRole {
            account,
            role,
            reply,
        } => set_role::handle(sim, account, role, reply),
        AdminEvent::Disconnect { character, reply } => disconnect::handle(sim, character, reply),
        AdminEvent::Suspend {
            character,
            whole_account,
            suspended,
            reply,
        } => suspend::handle(sim, character, whole_account, suspended, reply),
        AdminEvent::Rename {
            character,
            name,
            username,
            reply,
        } => rename::handle(sim, character, name, username, reply),
        AdminEvent::EditGear {
            key,
            tier,
            name,
            stats,
            reply,
        } => edit_gear::handle(sim, key, tier, name, stats, reply),
        AdminEvent::EditItemRules { key, rules, reply } => {
            edit_item_rules::handle(sim, key, rules, reply)
        }
        AdminEvent::ConfigureMarket { pricing, reply } => {
            configure_market::handle(sim, pricing, reply)
        }
        AdminEvent::TuneMarket { change, reply } => tune_market::handle(sim, change, reply),
        AdminEvent::SaveQuest {
            id,
            quest,
            revision,
            reply,
        } => save_quest::handle(sim, id, quest, revision, reply),
        AdminEvent::MonsterGear { reply } => monster_gear::view(sim, reply),
        AdminEvent::SaveMonster { draft, reply } => monster_gear::save(sim, draft, reply),
        AdminEvent::MonsterDrops { reply } => monster_gear::drops(sim, reply),
        AdminEvent::SaveDrops { draft, reply } => monster_gear::save_drops(sim, draft, reply),
        AdminEvent::SpawnSummary { reply } => world::spawns(sim, reply),
        AdminEvent::SpawnChange { change, reply } => world::change_spawns(sim, change, reply),
        AdminEvent::ResourceCapacity { reply } => {
            let _ = reply.send(Ok(crate::game::services::resource_flow::capacity(sim)));
            Ok(Vec::new())
        }
        AdminEvent::WorldRegions { reply } => world::regions(sim, reply),
        AdminEvent::WorldMap { region, reply } => world::map(sim, region, reply),
        AdminEvent::WorldSave {
            region,
            draft,
            reply,
        } => world::save(sim, region, draft, reply),
        AdminEvent::WorldResources {
            region,
            draft,
            reply,
        } => world::resources(sim, region, draft, reply),
        AdminEvent::WorldNpcs {
            region,
            draft,
            reply,
        } => world::npcs(sim, region, draft, reply),
        AdminEvent::Music { reply } => world::music(sim, reply),
        AdminEvent::MusicSave { draft, reply } => world::save_music(sim, draft, reply),
        AdminEvent::WorldTeleports { draft, reply } => world::teleports(sim, draft, reply),
        AdminEvent::WorldSafe {
            region,
            draft,
            reply,
        } => world::safe(sim, region, draft, reply),
    }
}
