//! Per-species monster decisions.
//!
//! Core code owns action timing, range checks, area damage, and the monster
//! memory container. A species file only decides what the monster wants to do
//! next.

use crate::content::combat::{CombatCatalog, MonsterDef};
use crate::game::combat::core::geometry::{distance, in_range};
use crate::game::combat::state::actor::Combatant;
use crate::game::combat::state::world::CombatWorld;
use crate::game::models::nav::Point;
use crate::game::services::world::World;

/// A hero position follows the navigation snapshot. A monster position is the
/// population point kept in combat state.
pub fn live_position(navigation: &World, actor: &Combatant) -> Option<Point> {
    if actor.is_hero() {
        navigation
            .snapshot(actor.id)
            .map(|snapshot| snapshot.position)
            .or(actor.point)
    } else {
        actor.point
    }
}

/// The pathfinding anchor for an actor, matching the old `Battle.anchor`.
pub fn anchor(navigation: &World, actor: &Combatant, region: &str) -> Option<Point> {
    if actor.is_hero() {
        return navigation.anchor(actor.id).or(actor.point);
    }
    let point = actor.point?;
    let Some(map) = navigation.map(region) else {
        return Some(point);
    };
    let index = map.nearest(point, 750, 500);
    (index >= 0).then(|| map.point(index)).or(Some(point))
}

/// Line of sight between two combat actors using their live positions and
/// pathfinding anchors.
pub fn line_of_sight(navigation: &World, from: &Combatant, to: &Combatant) -> bool {
    let Some(region) = from.region.as_deref().or(to.region.as_deref()) else {
        return true;
    };
    let (Some(start), Some(end)) = (
        anchor(navigation, from, region),
        anchor(navigation, to, region),
    ) else {
        return true;
    };
    navigation.clear(region, start, end)
}

/// Whether a monster can reach a target with its body radius and a clear
/// segment. The caller still decides whether the target is visible or allowed.
pub fn within_reach(navigation: &World, actor: &Combatant, target: &Combatant, range: f64) -> bool {
    if actor.hp <= 0 || target.hp <= 0 || target.dead {
        return false;
    }
    let (Some(actor_point), Some(target_point)) = (
        live_position(navigation, actor),
        live_position(navigation, target),
    ) else {
        return false;
    };
    let radius = if actor.is_monster() {
        actor.radius
    } else {
        target.radius
    };
    in_range(actor_point, target_point, radius, range) && line_of_sight(navigation, actor, target)
}

#[derive(Clone, Copy)]
pub struct MonsterCtx<'a> {
    pub world: &'a CombatWorld,
    pub navigation: &'a World,
    pub catalog: &'a CombatCatalog,
    pub actor: i64,
    pub target: Option<i64>,
    pub now: u64,
    /// True when the navigation grid has a clear segment to the target, or
    /// when the actor has no region and the caller cannot check it.
    pub line_of_sight: bool,
    /// A dormant dragon lair does not acquire targets. Its population slots
    /// are still active, so target selection must be gated separately.
    pub lair_asleep: bool,
}

impl<'a> MonsterCtx<'a> {
    pub fn actor(&self) -> Option<&'a Combatant> {
        self.world.actor(self.actor)
    }

    pub fn target(&self) -> Option<&'a Combatant> {
        self.target.and_then(|target| self.world.actor(target))
    }

    pub fn definition(&self) -> Option<&'a MonsterDef> {
        let actor = self.actor()?;
        self.catalog.monster(actor.species()?)
    }

    pub fn target_stealthed(&self) -> bool {
        let Some(target) = self.target() else {
            return false;
        };
        target.effects.entries().iter().any(|effect| {
            self.catalog
                .effect(&effect.effect_id)
                .is_some_and(|definition| definition.tags.iter().any(|tag| tag == "stealth"))
        })
    }

    pub fn distance(&self) -> Option<f64> {
        let actor = self.actor()?;
        let target = self.target()?;
        Some(distance(
            live_position(self.navigation, actor)?,
            live_position(self.navigation, target)?,
        ))
    }

    pub fn in_reach(&self, range: f64) -> bool {
        if !self.line_of_sight {
            return false;
        }
        let Some(actor) = self.actor() else {
            return false;
        };
        let Some(target) = self.target() else {
            return false;
        };
        let (Some(actor_point), Some(target_point)) = (
            live_position(self.navigation, actor),
            live_position(self.navigation, target),
        ) else {
            return false;
        };
        let radius = if actor.is_monster() {
            actor.radius
        } else {
            target.radius
        };
        in_range(actor_point, target_point, radius, range)
    }

    /// Nearest living hostile hero inside the monster's aggro radius. This
    /// mirrors the population decision that runs before an action is chosen.
    pub fn nearest_hostile(&self) -> Option<i64> {
        if self.lair_asleep {
            return None;
        }
        let actor = self.actor()?;
        let point = actor.point?;
        if actor.aggro_radius <= 0.0 && !actor.retaliating() {
            return None;
        }
        let region = actor.region.as_deref();
        let species = actor.species();
        let quarry = actor.target.or_else(|| {
            if species != Some("gloomfang") {
                return None;
            }
            self.world
                .actors
                .values()
                .filter(|other| {
                    other.id != actor.id
                        && other.is_monster()
                        && other.species() == species
                        && other.region == actor.region
                        && other.hp > 0
                        && !other.dead
                })
                .find_map(|other| other.target)
        });
        let mut chosen: Option<(i64, f64)> = None;
        for other in self.world.actors.values() {
            if other.id == actor.id
                || other.hp <= 0
                || other.dead
                || !other.is_hero()
                || other.region != actor.region
                || !self.world.hostile(actor.id, other.id)
            {
                continue;
            }
            if other.effects.entries().iter().any(|effect| {
                self.catalog
                    .effect(&effect.effect_id)
                    .is_some_and(|definition| definition.tags.iter().any(|tag| tag == "stealth"))
            }) {
                continue;
            }
            let Some(other_point) = live_position(self.navigation, other) else {
                continue;
            };
            if region.is_some_and(|region| {
                self.navigation
                    .monster_forbidden(region, species, other_point)
            }) {
                continue;
            }
            let gap = distance(point, other_point);
            let is_quarry = quarry == Some(other.id);
            let limit = if is_quarry {
                actor.leash * 2.0
            } else {
                actor.leash
            };
            if actor
                .home
                .is_some_and(|home| distance(home, other_point) > limit)
            {
                continue;
            }
            if is_quarry {
                chosen = Some((other.id, gap));
                break;
            }
            if gap <= actor.aggro_radius && chosen.is_none_or(|(_, best)| gap < best) {
                chosen = Some((other.id, gap));
            }
        }
        chosen.map(|(id, _)| id)
    }

    /// The target a pack mate is already fighting. Gloomfangs use this to join
    /// a fight without needing their own aggro check.
    pub fn pack_target(&self) -> Option<i64> {
        let actor = self.actor()?;
        let species = actor.species()?;
        let region = actor.region.as_deref();
        self.world
            .actors
            .values()
            .filter(|other| {
                other.id != actor.id
                    && other.is_monster()
                    && other.species() == Some(species)
                    && other.region == actor.region
                    && other.hp > 0
                    && !other.dead
            })
            .filter_map(|other| other.target)
            .filter(|target| {
                self.world.actor(*target).is_some_and(|target| {
                    if target.hp <= 0 || target.dead || !target.is_hero() {
                        return false;
                    }
                    if target.region != actor.region {
                        return false;
                    }
                    if target.effects.entries().iter().any(|effect| {
                        self.catalog
                            .effect(&effect.effect_id)
                            .is_some_and(|definition| {
                                definition.tags.iter().any(|tag| tag == "stealth")
                            })
                    }) {
                        return false;
                    }
                    let Some(target_point) = live_position(self.navigation, target) else {
                        return false;
                    };
                    if region.is_some_and(|region| {
                        self.navigation
                            .monster_forbidden(region, Some(species), target_point)
                    }) {
                        return false;
                    }
                    actor
                        .home
                        .is_none_or(|home| distance(home, target_point) <= actor.leash * 2.0)
                })
            })
            .find(|target| self.world.hostile(actor.id, *target))
    }

    pub fn nova_active(&self) -> bool {
        self.actor().is_some_and(|actor| actor.nova_active())
    }

    pub fn enraged(&self) -> bool {
        self.actor()
            .is_some_and(|actor| actor.hp * 2 <= actor.original_max_hp)
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MonsterStep {
    Wait,
    Chase,
    Attack {
        ability_key: String,
        target: i64,
    },
    Skill {
        ability_key: String,
        target: Option<i64>,
    },
    Target {
        target: i64,
    },
}

pub trait MonsterBehavior: Sync {
    /// Movement speed in metres per second. Pack hunters can move faster.
    fn move_speed(&self) -> i32 {
        2
    }

    /// Key used for a nova windup. Species files name their signature attack.
    fn nova_cast_key(&self) -> Option<&'static str> {
        None
    }

    fn think(&self, _ctx: &MonsterCtx<'_>) -> MonsterStep {
        MonsterStep::Wait
    }

    /// Population decision: choose a target and whether to move. This maps to
    /// `MonsterPopulation.decide`, which runs on a thirty-tick cadence.
    fn decide(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_decide(ctx)
    }

    /// Combat turn: choose an action for the current target. This maps to the
    /// attack-selection part of `Battle.turn(Mob)`, which runs every five ticks.
    fn action(&self, ctx: &MonsterCtx<'_>) -> MonsterStep {
        default_action(ctx)
    }
}

/// The key shown in a monster swing and windup. A nova uses the species key;
/// an innate basic attack uses its base name; everything else uses the action
/// key. This matches `Mob.castKey`.
pub fn cast_key(
    species: &str,
    definition: Option<&MonsterDef>,
    action_key: &str,
    slot: u8,
    nova: bool,
) -> String {
    if nova {
        if let Some(key) = get(species).and_then(|behavior| behavior.nova_cast_key()) {
            return key.to_string();
        }
        if definition.is_some_and(|definition| definition.collector) {
            return "shared_tithe".to_string();
        }
        return "eclipse_nova".to_string();
    }
    if slot == 0
        && let Some(definition) = definition
        && definition.basic.is_empty()
        && !definition.innate.is_empty()
    {
        return definition.innate.clone();
    }
    action_key.to_string()
}

mod aetherling;
mod aurora_ray;
mod azure_dragon;
mod bear;
mod bear_cub;
mod bee;
mod bilewraith;
mod black_dragon;
mod black_dragon_brood_fire;
mod black_dragon_brood_frost;
mod black_dragon_brood_thunder;
mod cinder_eye;
mod cindermaw;
mod cloudhart;
mod crystal_crocodile;
mod crystal_serpent;
mod deer;
mod duck;
mod dune_reaver;
mod eclipse_seraph;
mod elephant_calf;
mod giltwatch;
mod glass_stinger;
mod gloomfang;
mod golem1;
mod golem2;
mod golem3;
mod ice_queen;
mod kharoz;
mod khepra;
mod knellwing;
mod lamb;
mod mama_elephant;
mod maw_of_dust;
mod mire_harrower;
mod mole;
mod opal_cobra;
mod ossivar;
mod papa_elephant;
mod peacock;
mod piglet;
mod prismarch;
mod pyre_herald;
mod rimefang;
mod road_bowyer;
mod road_breaker;
mod road_hexer;
mod road_knife;
mod road_warden;
mod siltmaw;
mod sirocco;
mod slagback;
mod spire_drake;
mod sun_scarab;
mod tideclaw;
mod vampire_countess;
mod vesper_owl;
mod vesperion;
mod veyl;
mod vorrakh;
mod wolf;

static REGISTRY: &[(&str, &dyn MonsterBehavior)] = &[
    ("bee", &bee::BEHAVIOR),
    ("bear", &bear::BEHAVIOR),
    ("bear_cub", &bear_cub::BEHAVIOR),
    ("wolf", &wolf::BEHAVIOR),
    ("peacock", &peacock::BEHAVIOR),
    ("deer", &deer::BEHAVIOR),
    ("lamb", &lamb::BEHAVIOR),
    ("duck", &duck::BEHAVIOR),
    ("papa_elephant", &papa_elephant::BEHAVIOR),
    ("mama_elephant", &mama_elephant::BEHAVIOR),
    ("elephant_calf", &elephant_calf::BEHAVIOR),
    ("mole", &mole::BEHAVIOR),
    ("piglet", &piglet::BEHAVIOR),
    ("black_dragon", &black_dragon::BEHAVIOR),
    (
        "black_dragon_brood_fire",
        &black_dragon_brood_fire::BEHAVIOR,
    ),
    (
        "black_dragon_brood_frost",
        &black_dragon_brood_frost::BEHAVIOR,
    ),
    (
        "black_dragon_brood_thunder",
        &black_dragon_brood_thunder::BEHAVIOR,
    ),
    ("vorrakh", &vorrakh::BEHAVIOR),
    ("khepra", &khepra::BEHAVIOR),
    ("siltmaw", &siltmaw::BEHAVIOR),
    ("pyre_herald", &pyre_herald::BEHAVIOR),
    ("slagback", &slagback::BEHAVIOR),
    ("cindermaw", &cindermaw::BEHAVIOR),
    ("veyl", &veyl::BEHAVIOR),
    ("kharoz", &kharoz::BEHAVIOR),
    ("ossivar", &ossivar::BEHAVIOR),
    ("golem1", &golem1::BEHAVIOR),
    ("golem2", &golem2::BEHAVIOR),
    ("golem3", &golem3::BEHAVIOR),
    ("giltwatch", &giltwatch::BEHAVIOR),
    ("gloomfang", &gloomfang::BEHAVIOR),
    ("road_breaker", &road_breaker::BEHAVIOR),
    ("road_bowyer", &road_bowyer::BEHAVIOR),
    ("road_hexer", &road_hexer::BEHAVIOR),
    ("road_knife", &road_knife::BEHAVIOR),
    ("road_warden", &road_warden::BEHAVIOR),
    ("mire_harrower", &mire_harrower::BEHAVIOR),
    ("bilewraith", &bilewraith::BEHAVIOR),
    ("knellwing", &knellwing::BEHAVIOR),
    ("cinder_eye", &cinder_eye::BEHAVIOR),
    ("cloudhart", &cloudhart::BEHAVIOR),
    ("vesper_owl", &vesper_owl::BEHAVIOR),
    ("spire_drake", &spire_drake::BEHAVIOR),
    ("tideclaw", &tideclaw::BEHAVIOR),
    ("aurora_ray", &aurora_ray::BEHAVIOR),
    ("aetherling", &aetherling::BEHAVIOR),
    ("ice_queen", &ice_queen::BEHAVIOR),
    ("vampire_countess", &vampire_countess::BEHAVIOR),
    ("crystal_crocodile", &crystal_crocodile::BEHAVIOR),
    ("crystal_serpent", &crystal_serpent::BEHAVIOR),
    ("sun_scarab", &sun_scarab::BEHAVIOR),
    ("opal_cobra", &opal_cobra::BEHAVIOR),
    ("sirocco", &sirocco::BEHAVIOR),
    ("glass_stinger", &glass_stinger::BEHAVIOR),
    ("maw_of_dust", &maw_of_dust::BEHAVIOR),
    ("dune_reaver", &dune_reaver::BEHAVIOR),
    ("prismarch", &prismarch::BEHAVIOR),
    ("vesperion", &vesperion::BEHAVIOR),
    ("rimefang", &rimefang::BEHAVIOR),
    ("azure_dragon", &azure_dragon::BEHAVIOR),
    ("eclipse_seraph", &eclipse_seraph::BEHAVIOR),
];

pub fn get(species: &str) -> Option<&'static dyn MonsterBehavior> {
    REGISTRY
        .iter()
        .find(|(name, _)| *name == species)
        .map(|(_, behavior)| *behavior)
}

/// The shared decision used by monsters without a species override.

/// Movement decision used by `MonsterDecideDue`.
pub fn default_decide(ctx: &MonsterCtx<'_>) -> MonsterStep {
    let Some(definition) = ctx.definition() else {
        return MonsterStep::Wait;
    };
    if ctx.target().is_none() {
        return match ctx.nearest_hostile() {
            Some(target) => MonsterStep::Target { target },
            None => MonsterStep::Wait,
        };
    }
    if ctx.target_stealthed() {
        return MonsterStep::Wait;
    }
    if !ctx.line_of_sight {
        return MonsterStep::Chase;
    }
    if ctx
        .distance()
        .is_some_and(|distance| distance > definition.reach)
    {
        return MonsterStep::Chase;
    }
    MonsterStep::Wait
}

/// Action selection used by `MonsterThinkDue`. It never changes the target or
/// starts a chase; those belong to the population decision.
pub fn default_action(ctx: &MonsterCtx<'_>) -> MonsterStep {
    let Some(definition) = ctx.definition() else {
        return MonsterStep::Wait;
    };
    let Some(target) = ctx.target() else {
        return MonsterStep::Wait;
    };
    let Some(actor) = ctx.actor() else {
        return MonsterStep::Wait;
    };
    if target.dead || target.hp <= 0 || actor.controlled(ctx.catalog) {
        return MonsterStep::Wait;
    }
    if !ctx.line_of_sight || ctx.target_stealthed() || !ctx.in_reach(definition.reach) {
        return MonsterStep::Wait;
    }
    if actor.silenced(ctx.catalog) && definition.basic.is_empty() && definition.reach > 2.0 {
        return MonsterStep::Wait;
    }
    if !actor.silenced(ctx.catalog) {
        for key in &definition.skills {
            let Some(ability) = ctx.catalog.ability(key) else {
                continue;
            };
            if actor.cooldowns.get(key).copied().unwrap_or(0) > ctx.now {
                continue;
            }
            let range = definition.reach.min(f64::from(ability.trigger_range));
            if ctx.in_reach(range) {
                return MonsterStep::Skill {
                    ability_key: key.clone(),
                    target: Some(target.id),
                };
            }
        }
    }
    let basic = definition.basic_key();
    if basic.is_empty() {
        return MonsterStep::Wait;
    }
    MonsterStep::Attack {
        ability_key: basic.to_string(),
        target: target.id,
    }
}

pub fn default_step(ctx: &MonsterCtx<'_>) -> MonsterStep {
    let Some(definition) = ctx.definition() else {
        return MonsterStep::Wait;
    };
    if ctx.target().is_none() {
        return match ctx.nearest_hostile() {
            Some(target) => MonsterStep::Target { target },
            None => MonsterStep::Wait,
        };
    }
    let Some(target) = ctx.target() else {
        return MonsterStep::Wait;
    };
    let Some(actor) = ctx.actor() else {
        return MonsterStep::Wait;
    };
    if target.dead || target.hp <= 0 || actor.controlled(ctx.catalog) {
        return MonsterStep::Wait;
    }
    if !ctx.line_of_sight {
        return MonsterStep::Chase;
    }
    if ctx.target_stealthed() {
        return if ctx.in_reach(definition.reach) {
            MonsterStep::Wait
        } else {
            MonsterStep::Chase
        };
    }
    if !ctx.in_reach(definition.reach) {
        return MonsterStep::Chase;
    }
    if actor.silenced(ctx.catalog) && definition.basic.is_empty() && definition.reach > 2.0 {
        return MonsterStep::Wait;
    }
    if !actor.silenced(ctx.catalog) {
        for key in &definition.skills {
            let Some(ability) = ctx.catalog.ability(key) else {
                continue;
            };
            if actor.cooldowns.get(key).copied().unwrap_or(0) > ctx.now {
                continue;
            }
            let range = definition.reach.min(f64::from(ability.trigger_range));
            if ctx.in_reach(range) {
                return MonsterStep::Skill {
                    ability_key: key.clone(),
                    target: Some(target.id),
                };
            }
        }
    }
    let basic = definition.basic_key();
    if basic.is_empty() {
        return MonsterStep::Wait;
    }
    MonsterStep::Attack {
        ability_key: basic.to_string(),
        target: target.id,
    }
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::*;
    use crate::content::combat::CombatCatalog;
    use crate::game::combat::state::world::CombatWorld;
    use crate::game::models::nav::Point;

    fn setup() -> (World, CombatCatalog, CombatWorld) {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let world = World::load_regions(&root.join("server/maps"), &["desert"]).unwrap();
        let catalog = CombatCatalog::load(root.join("data")).unwrap();
        let mut combat = CombatWorld::new();
        let mut hero = Combatant::new_hero(1, "Hero", Some(Point::new(0, 0, 0)));
        hero.region = Some("desert".to_string());
        combat.insert_actor(hero);
        let mut monster = Combatant::new_monster(
            2,
            "bee",
            "Bee",
            100,
            0.4,
            Some(Point::new(1000, 0, 0)),
            10,
            10,
            10,
            0,
        );
        monster.region = Some("desert".to_string());
        monster.home = Some(Point::new(1000, 0, 0));
        monster.leash = 1000.0;
        monster.aggro_radius = 1000.0;
        combat.insert_actor(monster);
        (world, catalog, combat)
    }

    #[test]
    fn monsters_ignore_heroes_inside_the_bazaar() {
        let (world, catalog, combat) = setup();
        let ctx = MonsterCtx {
            world: &combat,
            navigation: &world,
            catalog: &catalog,
            actor: 2,
            target: None,
            now: 0,
            line_of_sight: true,
            lair_asleep: false,
        };
        assert_eq!(ctx.nearest_hostile(), None);

        let mut moved = combat;
        moved.actor_mut(1).unwrap().point = Some(Point::new(60_000, 0, 0));
        let ctx = MonsterCtx {
            world: &moved,
            navigation: &world,
            catalog: &catalog,
            actor: 2,
            target: None,
            now: 0,
            line_of_sight: true,
            lair_asleep: false,
        };
        assert_eq!(ctx.nearest_hostile(), Some(1));
    }

    #[test]
    fn monsters_chase_when_sight_is_blocked() {
        let (world, catalog, mut combat) = setup();
        combat.actor_mut(1).unwrap().point = Some(Point::new(1000, 0, 0));
        combat.actor_mut(2).unwrap().target = Some(1);
        let ctx = MonsterCtx {
            world: &combat,
            navigation: &world,
            catalog: &catalog,
            actor: 2,
            target: Some(1),
            now: 0,
            line_of_sight: false,
            lair_asleep: false,
        };
        assert_eq!(default_step(&ctx), MonsterStep::Chase);
    }
}
