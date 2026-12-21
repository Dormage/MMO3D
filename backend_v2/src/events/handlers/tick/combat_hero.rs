use anyhow::Result;

use crate::events::{AbilityAction, AbilityEvent, Event, TickEvent};
use crate::game::combat::state::action::ActionSource;
use crate::game::services::battle;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    tick: u64,
    region: String,
    heroes: Vec<i64>,
    hero_index: usize,
    remaining: Vec<String>,
    moving: Vec<i64>,
) -> Result<Vec<Event>> {
    let Some(&hero_id) = heroes.get(hero_index) else {
        return Ok(vec![Event::Tick(TickEvent::CombatMobs {
            tick,
            region,
            remaining,
            moving,
        })]);
    };
    let slots = battle::hero_turn(sim, &region, hero_id, tick as i64);
    let mut events = Vec::new();
    for slot in slots {
        let key = sim
            .heroes
            .get(&hero_id)
            .map(|hero| hero.action(slot, &sim.catalogs.items))
            .unwrap_or_default();
        let action = AbilityAction {
            action_id: 0,
            conn: None,
            sequence: 0,
            actor: hero_id,
            region: region.clone(),
            slot: u8::try_from(slot).unwrap_or(u8::MAX),
            target: None,
            source: ActionSource::Equipment {
                slot: u8::try_from(slot).unwrap_or(u8::MAX),
            },
            phase: None,
        };
        if let Some(ability) = AbilityEvent::for_key(&key, action) {
            events.push(Event::Ability(ability));
        }
    }
    if hero_index + 1 < heroes.len() {
        events.push(Event::Tick(TickEvent::CombatHero {
            tick,
            region,
            heroes,
            hero_index: hero_index + 1,
            remaining,
            moving,
        }));
    } else {
        events.push(Event::Tick(TickEvent::CombatMobs {
            tick,
            region,
            remaining,
            moving,
        }));
    }
    Ok(events)
}
