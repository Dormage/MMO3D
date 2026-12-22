use anyhow::Result;

use crate::events::CombatEvent;
use crate::events::event::{Event, Phase};
use crate::game::combat::core::effects;
use crate::game::combat::state::effect::EffectRemoval;
use crate::sim::state::Sim;

pub(super) fn handle(sim: &mut Sim, target: i64, instance: u64) -> Result<Vec<Event>> {
    let inactive = sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_monster() && !super::common::battle_active(sim, actor));
    if inactive {
        return Ok(vec![Event::Scheduled {
            at: super::common::next_battle_step(sim),
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::EffectExpireDue {
                target,
                instance,
                monster: true,
            })),
        }]);
    }
    if sim
        .combat
        .actor(target)
        .is_some_and(|actor| actor.is_hero() && sim.tick < actor.duel_ready)
    {
        return Ok(vec![Event::Scheduled {
            at: super::common::next_battle_step(sim),
            phase: Phase::Simulation,
            event: Box::new(Event::Combat(CombatEvent::EffectExpireDue {
                target,
                instance,
                monster: false,
            })),
        }]);
    }
    let due = sim
        .combat
        .actor(target)
        .filter(|actor| !actor.frozen)
        .and_then(|actor| actor.effects.get(instance))
        .is_some_and(|effect| effect.expires_tick != 0 && effect.expires_tick <= sim.tick);
    if !due {
        return Ok(Vec::new());
    }
    let catalog = sim.catalogs.combat.clone();
    Ok(effects::remove(
        &mut sim.combat,
        &catalog,
        target,
        instance,
        EffectRemoval::Expired,
    ))
}
