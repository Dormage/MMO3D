use anyhow::Result;

use crate::events::Event;
use crate::game::combat::abilities;
use crate::game::combat::core::context::AbilityCtx;
use crate::sim::state::Sim;

/// Resolve one target of a monster attack after the previous target finished.
pub(super) fn handle(
    sim: &mut Sim,
    actor: i64,
    action_id: u64,
    ability_key: &str,
    tier: i32,
    slot: u8,
    target: i64,
    shares: i32,
) -> Result<Vec<Event>> {
    let Some(plugin) = abilities::get(ability_key) else {
        return Ok(Vec::new());
    };
    let catalog = sim.catalogs.combat.clone();
    let ctx = AbilityCtx {
        world: &sim.combat,
        navigation: &sim.world,
        catalog: &catalog,
        actor,
        target: Some(target),
        action_id,
        ability_key,
        tier,
        slot,
        now: sim.tick,
        incoming: Some(shares),
    };
    Ok(plugin.resolve(&ctx))
}
