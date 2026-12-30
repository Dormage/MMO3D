//! Per-character quest state and the rules around it.
//!
//! This is the stateful half of the quest port. It mirrors Java
//! `QuestService`: SQLite holds the rows, while the simulation keeps the
//! ordered progress map that the client sees.

use std::collections::hash_map::DefaultHasher;
use std::hash::{Hash, Hasher};

use indexmap::IndexMap;

use crate::content::quests::{
    MarketReward, Objective, QuestCatalog, QuestDefinition, required_count,
};
use crate::game::models::inventory::{BAG, Bag, consume, numbered, store_item};
use crate::protocol::messages::quest_update::{ObjectiveState, QuestState, QuestUpdate};
use crate::sim::state::Sim;
use crate::storage::market::Prize;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Cause {
    Kill,
    Gather,
    Craft,
    Talk,
    Quest,
}

#[derive(Debug, Clone)]
pub struct Progress {
    pub state: String,
    pub counts: IndexMap<String, i32>,
    pub completed_at: i64,
}

impl Default for Progress {
    fn default() -> Self {
        Self {
            state: "active".to_string(),
            counts: IndexMap::new(),
            completed_at: 0,
        }
    }
}

#[derive(Debug, Clone, Default)]
pub struct QuestLog {
    pub states: IndexMap<String, Progress>,
    pub version: i64,
    pub message: String,
    /// Hash of the last view sent to a session. Used to ignore bag changes
    /// that do not move any objective.
    pub view_hash: Option<u64>,
}

const WELCOME: &str = "joining_the_world";

/// Load quest state for a character entering the world. This also performs the
/// automatic acceptance of the welcome quest.
pub(crate) fn load(sim: &mut Sim, id: i64) -> Result<(), String> {
    let rows = sim.store.quests(id).map_err(|error| {
        eprintln!("[quest] loading character {id}: {error:#}");
        "Could not load quests.".to_string()
    })?;
    let mut log = QuestLog::default();
    for row in rows {
        let counts: IndexMap<String, i32> = serde_json::from_str(&row.progress).unwrap_or_default();
        log.states.insert(
            row.quest_id,
            Progress {
                state: row.state,
                counts,
                completed_at: row.completed_at.unwrap_or(0),
            },
        );
    }
    let catalog = sim.catalogs.quests.clone();
    for quest in done_by_siblings(sim, &catalog, id)? {
        // It may have the one of another town.
        let own = twins(&catalog, &quest).find(|twin| log.states.contains_key(twin));
        let quest = own.unwrap_or(quest);
        let state = log.states.entry(quest.clone()).or_default();
        if state.state == "completed" {
            continue;
        }
        sim.store
            .skip_quest(id, &quest, i64::from(catalog.revision()), sim.now_ms)
            .map_err(|error| {
                eprintln!("[quest] skipping {quest} for character {id}: {error:#}");
                "Could not load quests.".to_string()
            })?;
        state.state = "completed".to_string();
        state.completed_at = sim.now_ms;
    }
    if let Some(welcome) = welcome_quest(sim, &catalog, &log, id)? {
        let mut joined = Progress::default();
        joined.counts.insert("arrival".to_string(), 1);
        let progress =
            serde_json::to_string(&joined.counts).unwrap_or_else(|_| "{\"arrival\":1}".to_string());
        let accepted = sim
            .store
            .accept_quest(
                id,
                &welcome,
                &progress,
                i64::from(catalog.revision()),
                sim.now_ms,
            )
            .map_err(|error| {
                eprintln!("[quest] accepting welcome quest for character {id}: {error:#}");
                "Could not load quests.".to_string()
            })?;
        if accepted {
            log.states.insert(welcome, joined);
        }
    }
    sim.quests.insert(id, log);
    Ok(())
}

/// Quests with one reward per account that another character has finished.
fn done_by_siblings(sim: &Sim, catalog: &QuestCatalog, id: i64) -> Result<Vec<String>, String> {
    let mut quests = sim.store.quests_of_siblings(id).map_err(|error| {
        eprintln!("[quest] other characters of {id}: {error:#}");
        "Could not load quests.".to_string()
    })?;
    quests.retain(|quest| {
        let definition = catalog.definition(quest);
        definition.is_some_and(|definition| definition.once_per_account)
    });
    Ok(quests)
}

/// The welcome quest of the character's home city, unless they have one.
fn welcome_quest(
    sim: &Sim,
    catalog: &QuestCatalog,
    log: &QuestLog,
    id: i64,
) -> Result<Option<String>, String> {
    let mut quests = vec![WELCOME.to_string()];
    quests.extend(twins(catalog, WELCOME));
    if quests.iter().any(|quest| log.states.contains_key(quest)) {
        return Ok(None);
    }
    let home = sim.store.home_city(id).map_err(|error| {
        eprintln!("[quest] home of character {id}: {error:#}");
        "Could not load quests.".to_string()
    })?;
    Ok(quests.into_iter().find(|quest| {
        catalog.definition(quest).is_some_and(|definition| {
            let giver = definition.giver.as_ref();
            definition.active == Some(true)
                && giver.is_some_and(|giver| giver.region.as_deref() == Some(home.as_str()))
        })
    }))
}

pub(crate) fn stamp(sim: &Sim, id: i64) -> Option<String> {
    let log = sim.quests.get(&id)?;
    Some(format!(
        "{}:{}",
        sim.catalogs.quests.revision(),
        log.version
    ))
}

pub(crate) fn reject(sim: &mut Sim, id: i64, reason: Option<&str>) {
    let Some(log) = sim.quests.get_mut(&id) else {
        return;
    };
    log.message = reason.unwrap_or("Quest unavailable.").to_string();
    log.version += 1;
}

pub(crate) fn accept(sim: &mut Sim, id: i64, quest: &str, npc: i32) -> Result<(), String> {
    let catalog = sim.catalogs.quests.clone();
    let definition = catalog.definition(quest).ok_or("Unknown quest.")?;
    let region = sim
        .world
        .snapshot(id)
        .map(|snapshot| snapshot.region)
        .unwrap_or_default();
    let giver = definition.giver.as_ref().ok_or("Visit the quest giver.")?;
    if giver.npc != Some(npc) || giver.region.as_deref() != Some(region.as_str()) {
        return Err("Visit the quest giver.".to_string());
    }
    let log = sim.quests.get(&id).ok_or("That quest is unavailable.")?;
    if twins(&catalog, quest).any(|twin| log.states.contains_key(&twin)) {
        return Err("You already have this quest from another town.".to_string());
    }
    if let Some(existing) = log.states.get(quest) {
        return Err(if existing.state == "completed" {
            "You have already completed that quest.".to_string()
        } else {
            "You already have that quest.".to_string()
        });
    }
    if definition.active != Some(true) {
        return Err("That quest is no longer offered.".to_string());
    }
    if !prerequisites_met(&catalog, quest, log, &definition) {
        return Err("You have not unlocked that quest.".to_string());
    }
    let accepted = sim
        .store
        .accept_quest(id, quest, "{}", i64::from(catalog.revision()), sim.now_ms)
        .map_err(|error| {
            eprintln!("[quest] accepting {quest} for character {id}: {error:#}");
            "Quest save failed.".to_string()
        })?;
    if !accepted {
        return Err("That quest is unavailable.".to_string());
    }
    if let Some(log) = sim.quests.get_mut(&id) {
        log.states.insert(quest.to_string(), Progress::default());
        log.version += 1;
    }
    Ok(())
}

pub(crate) fn complete(sim: &mut Sim, id: i64, quest: &str, npc: i32) -> Result<(), String> {
    let catalog = sim.catalogs.quests.clone();
    let definition = catalog.definition(quest);
    let region = sim
        .world
        .snapshot(id)
        .map(|snapshot| snapshot.region)
        .unwrap_or_default();
    let Some(definition) = definition else {
        return Err("That quest is not active.".to_string());
    };
    let current = sim
        .quests
        .get(&id)
        .and_then(|log| log.states.get(quest))
        .cloned()
        .ok_or("That quest is not active.")?;
    if current.state != "active" {
        return Err("That quest is not active.".to_string());
    }
    let turnin = definition
        .turnin
        .as_ref()
        .ok_or("Visit the quest turn-in.")?;
    if turnin.npc != Some(npc) || turnin.region.as_deref() != Some(region.as_str()) {
        return Err("Visit the quest turn-in.".to_string());
    }
    let bag = sim
        .inventories
        .get(&id)
        .map(|inventory| inventory.bag.clone())
        .ok_or("Bag changed. Try again.")?;
    let states = sim
        .quests
        .get(&id)
        .map(|log| log.states.clone())
        .ok_or("That quest is not active.")?;
    if !ready(&states, &definition, &current, &bag, &region) {
        return Err("You have not finished that quest yet.".to_string());
    }
    if definition.once_per_account {
        let done = done_by_siblings(sim, &catalog, id)?;
        if done.iter().any(|it| it == quest) || twins(&catalog, quest).any(|it| done.contains(&it))
        {
            return Err("Another of your characters already had this reward.".to_string());
        }
    }

    let mut next = bag.clone();
    let objectives = objectives(&definition);
    for objective in &objectives {
        let collect =
            objective.r#type.as_deref() == Some("collect") && objective.consume != Some(false);
        let deliver = objective.r#type.as_deref() == Some("deliver") && objective.item.is_some();
        if !collect && !deliver {
            continue;
        }
        let key = objective.item.as_deref().ok_or("Missing required items.")?;
        let tier = objective.tier.unwrap_or(0);
        consume(
            &mut next,
            key,
            tier,
            required_count(objective),
            objective.tier.is_none(),
        )?;
    }
    let rewards = definition
        .rewards
        .as_ref()
        .ok_or("Quest reward is missing.")?;
    next.gold = next
        .gold
        .checked_add(rewards.gold)
        .ok_or("Gold reward is too large.")?;
    if let Some(items) = &rewards.items {
        for reward in items.iter().flatten() {
            let key = reward.key.as_deref().ok_or("Missing reward item.")?;
            let tier = reward.tier.unwrap_or(1);
            let count = reward.count.unwrap_or(1);
            let item = next
                .mint(key, tier, count, &sim.catalogs.items)
                .map_err(|error| format!("Invalid reward item {key}: {error}"))?;
            store_item(&mut next.slots, item, BAG, &sim.catalogs.items)?;
        }
    }
    let prizes = from_market(sim, &rewards.market, &mut next)?;
    let previous_revision = sim
        .inventories
        .get(&id)
        .map(|inventory| inventory.revision())
        .ok_or("Bag changed. Try again.")?;
    next.rev += 1;
    let encoded = serde_json::to_string(&next).map_err(|error| error.to_string())?;
    if encoded.encode_utf16().count() > 60_000 {
        return Err("Wait for drops to expire.".to_string());
    }
    let progress = serde_json::to_string(&current.counts).map_err(|error| error.to_string())?;
    let saved = sim
        .store
        .complete_quest(
            id,
            previous_revision,
            &encoded,
            quest,
            &progress,
            i64::from(catalog.revision()),
            sim.now_ms,
            |connection| {
                prizes
                    .iter()
                    .try_for_each(|prize| sim.market.claim(connection, prize, id))
            },
        )
        .map_err(|error| {
            eprintln!("[quest] completing {quest} for character {id}: {error:#}");
            "Quest save failed.".to_string()
        })?;
    if !saved {
        reload_inventory(sim, id);
        return Err("Bag or quest changed. Try again.".to_string());
    }
    if let Some(inventory) = sim.inventories.get_mut(&id) {
        inventory.bag = next;
    }
    if let Some(log) = sim.quests.get_mut(&id)
        && let Some(current) = log.states.get_mut(quest)
    {
        current.state = "completed".to_string();
        current.completed_at = sim.now_ms;
        log.version += 1;
    }
    Ok(())
}

pub(crate) fn progress(
    sim: &mut Sim,
    id: i64,
    cause: Cause,
    target: &str,
    tier: Option<i32>,
    quantity: i32,
) {
    if target.is_empty() || quantity <= 0 {
        return;
    }
    let catalog = sim.catalogs.quests.clone();
    let region = sim
        .world
        .snapshot(id)
        .map(|snapshot| snapshot.region)
        .unwrap_or_default();
    let Some(bag) = sim
        .inventories
        .get(&id)
        .map(|inventory| inventory.bag.clone())
    else {
        return;
    };
    let Some(keys) = sim
        .quests
        .get(&id)
        .map(|log| log.states.keys().cloned().collect::<Vec<_>>())
    else {
        return;
    };
    let mut saved_any = false;
    for key in keys {
        let Some(states) = sim.quests.get(&id).map(|log| log.states.clone()) else {
            return;
        };
        let Some(current) = states.get(&key).cloned() else {
            continue;
        };
        if current.state != "active" {
            continue;
        }
        let Some(definition) = catalog.definition(&key) else {
            continue;
        };
        let mut next = current.clone();
        let mut changed = false;
        if cause == Cause::Quest {
            changed = objectives(&definition).iter().any(|objective| {
                objective.r#type.as_deref() == Some("quest")
                    && objective.quest.as_deref() == Some(target)
            });
        } else {
            let all = objectives(&definition);
            for index in 0..all.len() {
                let objective = &all[index];
                if definition.ordered
                    && index > 0
                    && !objective_complete(&all[index - 1], &states, &current, &bag, &region)
                {
                    break;
                }
                if objective_complete(objective, &states, &current, &bag, &region) {
                    continue;
                }
                if definition.ordered && !matches(cause, objective, target, tier, &region) {
                    break;
                }
                if objective.r#type.as_deref() != Some("collect")
                    && matches(cause, objective, target, tier, &region)
                {
                    if objective.r#type.as_deref() == Some("deliver")
                        && let Some(item) = objective.item.as_deref()
                        && count_item(&bag, item, objective.tier) < required_count(objective)
                    {
                        if definition.ordered {
                            break;
                        }
                        continue;
                    }
                    let objective_id = objective.id.clone().unwrap_or_default();
                    let before = current.counts.get(&objective_id).copied().unwrap_or(0);
                    let after = required_count(objective).min(before.saturating_add(quantity));
                    if after != before {
                        next.counts.insert(objective_id, after);
                        changed = true;
                    }
                    if definition.ordered {
                        break;
                    }
                } else if definition.ordered {
                    break;
                }
            }
        }
        if !changed {
            continue;
        }
        let encoded = serde_json::to_string(&next.counts).unwrap_or_else(|_| "{}".to_string());
        // Java changes the in-memory progress before the save. A failed save
        // still leaves the new counts visible until the next load.
        if let Some(log) = sim.quests.get_mut(&id)
            && let Some(current) = log.states.get_mut(&key)
        {
            *current = next;
        }
        match sim.store.save_quest_progress(
            id,
            &key,
            &encoded,
            i64::from(catalog.revision()),
            sim.now_ms,
        ) {
            Ok(_) => saved_any = true,
            Err(error) => {
                eprintln!("[quest] saving {key} for character {id}: {error:#}");
                if let Some(log) = sim.quests.get_mut(&id) {
                    log.message = "Quest save failed.".to_string();
                }
            }
        }
    }
    if saved_any && let Some(log) = sim.quests.get_mut(&id) {
        log.version += 1;
    }
}

/// Bag commits affect collect counts and deliver readiness.
pub(crate) fn touch_inventory(sim: &mut Sim, id: i64) {
    let catalog = sim.catalogs.quests.clone();
    let Some(log) = sim.quests.get(&id) else {
        return;
    };
    let affected = log.states.iter().any(|(quest, progress)| {
        if progress.state != "active" {
            return false;
        }
        let Some(definition) = catalog.definition(quest) else {
            return false;
        };
        objectives(&definition).iter().any(|objective| {
            objective.r#type.as_deref() == Some("collect")
                || (objective.r#type.as_deref() == Some("deliver") && objective.item.is_some())
        })
    });
    if !affected {
        return;
    }
    let region = sim
        .world
        .snapshot(id)
        .map(|snapshot| snapshot.region)
        .unwrap_or_default();
    let hash = {
        let Some(inventory) = sim.inventories.get(&id) else {
            return;
        };
        let (available, states) = view_parts(&catalog, log, &inventory.bag, &region);
        state_hash(&available, &states)
    };
    let Some(log) = sim.quests.get_mut(&id) else {
        return;
    };
    if log.view_hash == Some(hash) {
        return;
    }
    log.view_hash = Some(hash);
    log.version += 1;
}

pub(crate) fn view(sim: &mut Sim, id: i64) -> Option<QuestUpdate> {
    let catalog = sim.catalogs.quests.clone();
    let region = sim
        .world
        .snapshot(id)
        .map(|snapshot| snapshot.region)
        .unwrap_or_default();
    let (available, states, hash) = {
        let log = sim.quests.get(&id)?;
        let inventory = sim.inventories.get(&id)?;
        let (available, states) = view_parts(&catalog, log, &inventory.bag, &region);
        let hash = state_hash(&available, &states);
        (available, states, hash)
    };
    let message = {
        let log = sim.quests.get_mut(&id)?;
        log.view_hash = Some(hash);
        std::mem::take(&mut log.message)
    };
    Some(QuestUpdate {
        revision: catalog.revision(),
        definitions: catalog.definitions().into_iter().collect(),
        available,
        states,
        message,
    })
}

fn view_parts(
    catalog: &QuestCatalog,
    log: &QuestLog,
    bag: &Bag,
    region: &str,
) -> (Vec<String>, IndexMap<String, QuestState>) {
    let mut available = Vec::new();
    for (quest, definition) in catalog.definitions() {
        if definition.active == Some(true)
            && !log.states.contains_key(&quest)
            && prerequisites_met(catalog, &quest, log, &definition)
            && !twins(catalog, &quest).any(|twin| log.states.contains_key(&twin))
        {
            available.push(quest);
        }
    }
    let mut states = IndexMap::new();
    for (quest, current) in &log.states {
        let Some(definition) = catalog.definition(quest) else {
            continue;
        };
        let completed = current.state == "completed";
        let mut objectives_view = IndexMap::new();
        for objective in objectives(&definition) {
            let objective_id = objective.id.clone().unwrap_or_default();
            let count = required_count(&objective);
            objectives_view.insert(
                objective_id,
                ObjectiveState {
                    count,
                    progress: if completed {
                        count
                    } else {
                        progress_value(&objective, &log.states, current, bag)
                    },
                    complete: completed
                        || objective_complete(&objective, &log.states, current, bag, region),
                },
            );
        }
        states.insert(
            quest.clone(),
            QuestState {
                state: current.state.clone(),
                ready: completed || ready(&log.states, &definition, current, bag, region),
                completed_at: current.completed_at,
                objectives: objectives_view,
            },
        );
    }
    (available, states)
}

fn state_hash(available: &[String], states: &IndexMap<String, QuestState>) -> u64 {
    let mut hasher = DefaultHasher::new();
    available.hash(&mut hasher);
    states.len().hash(&mut hasher);
    for (quest, state) in states {
        quest.hash(&mut hasher);
        state.state.hash(&mut hasher);
        state.ready.hash(&mut hasher);
        state.completed_at.hash(&mut hasher);
        state.objectives.len().hash(&mut hasher);
        for (objective_id, objective) in &state.objectives {
            objective_id.hash(&mut hasher);
            objective.count.hash(&mut hasher);
            objective.progress.hash(&mut hasher);
            objective.complete.hash(&mut hasher);
        }
    }
    hasher.finish()
}

fn objectives(definition: &QuestDefinition) -> Vec<Objective> {
    definition
        .objectives
        .as_ref()
        .into_iter()
        .flat_map(|rows| rows.iter().flatten())
        .cloned()
        .collect()
}

/// Put random items of the Black Market's stock into the bag. The first weapon
/// must not depend on what is in stock: a new player has nothing else. The
/// tools are among the spares because somebody has to gather the materials for
/// the first gear on a new server.
fn from_market(sim: &Sim, rewards: &[MarketReward], bag: &mut Bag) -> Result<Vec<Prize>, String> {
    const TOOLS: [&str; 2] = ["pickaxe", "woodcutting_axe"];
    const SPARES: [&str; 3] = ["arming_sword", TOOLS[0], TOOLS[1]];
    let items = &sim.catalogs.items;
    let mut prizes: Vec<Prize> = Vec::new();
    for reward in rewards {
        let suits = |prize: &Prize| {
            let weapon = !TOOLS.contains(&prize.key.as_str())
                && items
                    .slot_for_key(&prize.key)
                    .is_ok_and(|slot| slot == "main_hand");
            (weapon || !reward.weapon)
                && items.definition(&prize.key, prize.tier as i32).is_ok()
                && prizes.iter().all(|taken| taken.uuid != prize.uuid)
        };
        let found = sim
            .market
            .choose(reward.lowest.into(), reward.highest.into(), suits)
            .map_err(|error| {
                eprintln!("[quest] drawing from the market: {error:#}");
                "Quest save failed.".to_string()
            })?;
        let item = match &found {
            Some(prize) => {
                let mut item = bag.mint(&prize.key, prize.tier as i32, 1, items)?;
                item.instance_id = Some(prize.uuid.clone());
                item.crafted_by = Some(prize.maker.clone());
                item
            }
            None if reward.weapon => {
                let spare = SPARES[rand::random_range(0..SPARES.len())];
                bag.mint(spare, 1, 1, items)?
            }
            None => continue,
        };
        store_item(&mut bag.slots, item, BAG, items)?;
        prizes.extend(found);
    }
    Ok(prizes)
}

/// The same quest in other towns.
fn twins(catalog: &QuestCatalog, quest: &str) -> impl Iterator<Item = String> {
    let all = catalog.definitions();
    let root = |id: &str| {
        let own = all.iter().find(|(key, _)| key == id);
        own.and_then(|(_, it)| it.same_as.clone())
            .unwrap_or_else(|| id.to_string())
    };
    let origin = root(quest);
    let twins: Vec<String> = all
        .iter()
        .filter(|(id, _)| id != quest && root(id) == origin)
        .map(|(id, _)| id.clone())
        .collect();
    twins.into_iter()
}

fn prerequisites_met(
    catalog: &QuestCatalog,
    quest: &str,
    log: &QuestLog,
    definition: &QuestDefinition,
) -> bool {
    let done = |quest: &str| {
        let state = log.states.get(quest);
        state.is_some_and(|state| state.state == "completed")
    };
    if quest == "bottled_thunder" && !log.states.contains_key("bee_venom") {
        return false;
    }
    let Some(required) = &definition.requires else {
        return true;
    };
    required
        .iter()
        .flatten()
        .all(|quest| done(quest) || twins(catalog, quest).any(|twin| done(&twin)))
}

fn ready(
    states: &IndexMap<String, Progress>,
    definition: &QuestDefinition,
    current: &Progress,
    bag: &Bag,
    region: &str,
) -> bool {
    if current.state == "completed" {
        return true;
    }
    objectives(definition)
        .iter()
        .all(|objective| objective_complete(objective, states, current, bag, region))
}

fn objective_complete(
    objective: &Objective,
    states: &IndexMap<String, Progress>,
    current: &Progress,
    bag: &Bag,
    _region: &str,
) -> bool {
    match objective.r#type.as_deref() {
        Some("collect") => {
            count_item(bag, objective.item.as_deref().unwrap_or(""), objective.tier)
                >= required_count(objective)
        }
        Some("quest") => states
            .get(objective.quest.as_deref().unwrap_or(""))
            .is_some_and(|target| target.state == "completed"),
        Some("deliver") => {
            let objective_id = objective.id.as_deref().unwrap_or("");
            current.counts.get(objective_id).copied().unwrap_or(0) >= required_count(objective)
                && (objective.item.is_none()
                    || count_item(bag, objective.item.as_deref().unwrap_or(""), objective.tier)
                        >= required_count(objective))
        }
        _ => {
            let objective_id = objective.id.as_deref().unwrap_or("");
            current.counts.get(objective_id).copied().unwrap_or(0) >= required_count(objective)
        }
    }
}

fn progress_value(
    objective: &Objective,
    states: &IndexMap<String, Progress>,
    current: &Progress,
    bag: &Bag,
) -> i32 {
    match objective.r#type.as_deref() {
        Some("collect") => required_count(objective).min(count_item(
            bag,
            objective.item.as_deref().unwrap_or(""),
            objective.tier,
        )),
        Some("quest") => i32::from(
            states
                .get(objective.quest.as_deref().unwrap_or(""))
                .is_some_and(|target| target.state == "completed"),
        ),
        _ => {
            let objective_id = objective.id.as_deref().unwrap_or("");
            required_count(objective).min(current.counts.get(objective_id).copied().unwrap_or(0))
        }
    }
}

fn matches(
    cause: Cause,
    objective: &Objective,
    target: &str,
    tier: Option<i32>,
    region: &str,
) -> bool {
    match cause {
        Cause::Kill => {
            objective.r#type.as_deref() == Some("kill")
                && objective.monster.as_deref() == Some(target)
                && objective
                    .region
                    .as_deref()
                    .is_none_or(|value| value == region)
        }
        Cause::Gather => {
            objective.r#type.as_deref() == Some("gather")
                && objective.resource.as_deref() == Some(target)
                && objective
                    .region
                    .as_deref()
                    .is_none_or(|value| value == region)
        }
        Cause::Craft => {
            objective.r#type.as_deref() == Some("craft")
                && objective.item.as_deref() == Some(target)
                && objective.tier.is_none_or(|required| Some(required) == tier)
        }
        Cause::Talk => {
            matches!(objective.r#type.as_deref(), Some("talk" | "deliver"))
                && objective.to.as_ref().is_some_and(|to| {
                    to.npc.map(|npc| npc.to_string()).as_deref() == Some(target)
                        && to.region.as_deref() == Some(region)
                })
        }
        Cause::Quest => false,
    }
}

fn count_item(bag: &Bag, key: &str, tier: Option<i32>) -> i32 {
    bag.slots
        .iter()
        .filter(|(slot, item)| {
            numbered(slot, BAG)
                && item.key == key
                && tier.is_none_or(|required| item.tier == required)
        })
        .map(|(_, item)| item.count)
        .sum()
}

fn reload_inventory(sim: &mut Sim, id: i64) {
    sim.inventories.remove(&id);
    if let Err(error) = crate::game::services::inventory::load(sim, id) {
        eprintln!("[quest] reloading bag for character {id}: {error}");
    }
}

#[cfg(test)]
mod tests {
    use std::path::Path;
    use std::sync::Arc;

    use super::*;
    use crate::config::Config;
    use crate::content::Catalogs;
    use crate::content::combat::CombatCatalog;
    use crate::content::items::ItemCatalog;
    use crate::content::monsters::MonsterCatalog;
    use crate::content::quests::QuestCatalog;
    use crate::events::handlers::dispatch;
    use crate::events::{Engine, Event, Metrics, MovementEvent};
    use crate::game::services::inventory;
    use crate::game::services::world::World;
    use crate::protocol::net::ConnectionRegistry;
    use crate::sim::state::SimServices;
    use crate::sim::status::LiveStatus;
    use crate::storage::Store;
    use crate::storage::market::BlackMarket;

    fn sim() -> Sim {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        let directory = tempfile::tempdir().unwrap();
        let db = directory.path().join("quest.sqlite");
        let config = Arc::new(
            Config::from_args([
                "--root".to_string(),
                root.display().to_string(),
                "--db".to_string(),
                db.display().to_string(),
            ])
            .unwrap(),
        );
        let mut world = World::load_regions(&root.join("backend_v2/maps"), &["town"]).unwrap();
        world
            .enable_npcs_with_defaults(
                "town",
                &root.join("backend_v2/tests/world-edits"),
                &root.join("data"),
                &root.join("backend_v2/data"),
            )
            .unwrap();
        let store = Arc::new(Store::open(config.db_path.clone()).unwrap());
        {
            let connection = store.connect().unwrap();
            connection
                .execute(
                    "INSERT INTO accounts(username,password) VALUES('tester','')",
                    [],
                )
                .unwrap();
            connection
                .execute(
                    "INSERT INTO characters(account_id,name,region,look) VALUES(1,'Tester','town',0)",
                    [],
                )
                .unwrap();
        }
        let market = Arc::new(
            BlackMarket::load(store.clone(), &root.join("data/black_market.json")).unwrap(),
        );
        let catalogs = Arc::new(Catalogs {
            combat: Arc::new(CombatCatalog::load(root.join("data")).unwrap()),
            items: Arc::new(
                ItemCatalog::load(
                    root.join("backend_v2/data/inventory.json"),
                    root.join("data/crafting.json"),
                    root.join("data/equipment.json"),
                )
                .unwrap(),
            ),
            monsters: Arc::new(
                MonsterCatalog::load(root.join("data"), root.join("backend_v2/data")).unwrap(),
            ),
            quests: Arc::new(
                QuestCatalog::load(
                    root.join("data/quests.json"),
                    root.join("assets/audio"),
                    root.join("voice_source"),
                )
                .unwrap(),
            ),
        });
        let mut sim = Sim::new(
            config,
            Arc::new(ConnectionRegistry::new()),
            Arc::new(LiveStatus::new()),
            world,
            catalogs,
            {
                let (events, input) = crate::sim::run::channel();
                std::mem::forget(input);
                events
            },
            SimServices { store, market },
        );
        sim.now_ms = 1_000_000;
        let mut engine = Engine::new(Arc::new(Metrics::disabled()));
        engine.enqueue(Event::Movement(MovementEvent::Spawn {
            id: 1,
            region: "town".to_string(),
        }));
        engine.drain(0, &mut |event| dispatch(&mut sim, event));
        sim
    }

    fn setup() -> Sim {
        let mut sim = sim();
        inventory::load(&mut sim, 1).unwrap();
        load(&mut sim, 1).unwrap();
        sim
    }

    fn view_of(sim: &mut Sim) -> QuestUpdate {
        super::view(sim, 1).unwrap()
    }

    #[test]
    fn loads_welcome_progress_and_completes_it() {
        let mut sim = setup();
        let log = sim.quests.get(&1).unwrap();
        assert_eq!(log.states["joining_the_world"].state, "active");
        assert_eq!(log.states["joining_the_world"].counts["arrival"], 1);
        assert_eq!(stamp(&sim, 1).as_deref(), Some("3:0"));

        let before = view_of(&mut sim);
        assert!(before.states["joining_the_world"].ready);
        assert_eq!(
            before.states["joining_the_world"].objectives["arrival"].progress,
            1
        );
        // Every other quest requires the welcome quest to be completed.
        assert!(before.available.is_empty());

        complete(&mut sim, 1, "joining_the_world", 105).unwrap();
        assert_eq!(sim.inventories[&1].bag.gold, 5000);
        // Nothing is in stock, so there is a plain weapon and nothing else.
        assert_eq!(sim.inventories[&1].bag.slots.len(), 1);
        assert_eq!(
            sim.quests[&1].states["joining_the_world"].state,
            "completed"
        );
        let after = view_of(&mut sim);
        assert_eq!(after.states["joining_the_world"].state, "completed");
        assert!(after.states["joining_the_world"].ready);
        assert_eq!(after.message, "");
        assert!(
            after
                .available
                .iter()
                .any(|value| value.as_str() == "first_savings")
        );
        assert_eq!(stamp(&sim, 1).as_deref(), Some("3:1"));
    }

    fn stock(sim: &Sim, rows: &[(&str, &str, i32)]) {
        let connection = sim.store.connect().unwrap();
        for (uuid, key, tier) in rows {
            connection
                .execute(
                    "INSERT INTO item_instances
                     (id,item_key,tier,creator_character_id,crafted_by,owner_id,created_ms)
                     VALUES(?1,?2,?3,1,'Tester',NULL,0)",
                    rusqlite::params![uuid, key, tier],
                )
                .unwrap();
            connection
                .execute(
                    "INSERT INTO market_pool VALUES(?1,?2,?3,1,0)",
                    rusqlite::params![uuid, key, tier],
                )
                .unwrap();
        }
    }

    fn left(sim: &Sim) -> Vec<String> {
        let connection = sim.store.connect().unwrap();
        let mut rows = connection
            .prepare("SELECT instance_id FROM market_pool ORDER BY 1")
            .unwrap();
        let ids = rows.query_map([], |row| row.get(0)).unwrap();
        ids.map(Result::unwrap).collect()
    }

    #[test]
    fn the_welcome_reward_comes_out_of_the_black_market() {
        let mut sim = setup();
        stock(
            &sim,
            &[
                ("a", "pickaxe", 1),
                ("b", "mace", 1),
                ("c", "cape", 1),
                ("d", "cape", 4),
                ("e", "mace", 5),
            ],
        );
        complete(&mut sim, 1, WELCOME, 105).unwrap();
        assert_eq!(left(&sim), ["a", "c", "e"]);
        let got: Vec<_> = sim.inventories[&1]
            .bag
            .slots
            .values()
            .map(|item| (item.key.as_str(), item.tier, item.instance_id.as_deref()))
            .collect();
        assert!(got.contains(&("mace", 1, Some("b"))));
        assert!(got.contains(&("cape", 4, Some("d"))));
        assert_eq!(got.len(), 2);
        let owners: i64 = sim
            .store
            .connect()
            .unwrap()
            .query_row(
                "SELECT count(*) FROM item_instances WHERE owner_id=1",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(owners, 2);
        // The reward is given once.
        assert!(complete(&mut sim, 1, WELCOME, 105).is_err());
        // The bag with the new items can be loaded again.
        inventory::load(&mut sim, 1).unwrap();
        assert_eq!(sim.inventories[&1].bag.slots.len(), 2);
    }

    #[test]
    fn a_better_reward_falls_back_to_a_lower_tier_and_a_full_bag_keeps_the_stock() {
        let mut sim = setup();
        stock(
            &sim,
            &[("a", "mace", 1), ("b", "cape", 2), ("c", "cape", 5)],
        );
        let full = sim.inventories.get_mut(&1).unwrap();
        for slot in 0..BAG {
            let item = full.bag.mint("mace", 1, 1, &sim.catalogs.items).unwrap();
            full.bag.slots.insert(slot.to_string(), item);
        }
        assert!(complete(&mut sim, 1, WELCOME, 105).is_err());
        assert_eq!(left(&sim), ["a", "b", "c"]);
        sim.inventories.get_mut(&1).unwrap().bag.slots.clear();
        complete(&mut sim, 1, WELCOME, 105).unwrap();
        assert_eq!(left(&sim), ["c"]);
    }

    #[test]
    fn each_city_has_its_own_welcome_and_nobody_gets_both() {
        let mut sim = sim();
        let change = "UPDATE characters SET home_city='desert'";
        sim.store.connect().unwrap().execute(change, []).unwrap();
        inventory::load(&mut sim, 1).unwrap();
        load(&mut sim, 1).unwrap();
        let desert = "joining_the_world_desert";
        assert_eq!(sim.quests[&1].states.len(), 1);
        assert_eq!(sim.quests[&1].states[desert].state, "active");
        assert!(accept(&mut sim, 1, WELCOME, 105).is_err());
        assert!(view_of(&mut sim).available.is_empty());
        // Finishing the welcome of either city unlocks the other quests.
        let log = sim.quests.get_mut(&1).unwrap();
        log.states[desert].state = "completed".to_string();
        assert_eq!(accept(&mut sim, 1, "first_savings", 105), Ok(()));
        assert!(accept(&mut sim, 1, WELCOME, 105).is_err());
    }

    #[test]
    fn only_one_character_of_an_account_gets_the_starter_reward() {
        let mut sim = setup();
        let change = "INSERT INTO characters(account_id,name,region,home_city)
                      SELECT account_id,'Second','desert','desert' FROM characters WHERE id=1";
        let second = {
            let connection = sim.store.connect().unwrap();
            connection.execute(change, []).unwrap();
            connection.last_insert_rowid()
        };
        // Both have the quest until one of them finishes it.
        load(&mut sim, second).unwrap();
        let desert = "joining_the_world_desert";
        assert_eq!(sim.quests[&second].states[desert].state, "active");
        complete(&mut sim, 1, WELCOME, 105).unwrap();
        assert_eq!(
            done_by_siblings(&sim, &sim.catalogs.quests, second).unwrap(),
            [WELCOME]
        );
        for _ in 0..2 {
            load(&mut sim, second).unwrap();
            let states = &sim.quests[&second].states;
            assert_eq!(states.len(), 1);
            assert_eq!(states[desert].state, "completed");
        }
        // A character made later never gets the quest, and can go on from there.
        let connection = sim.store.connect().unwrap();
        connection
            .execute(
                "DELETE FROM character_quests WHERE character_id=?1",
                [second],
            )
            .unwrap();
        drop(connection);
        load(&mut sim, second).unwrap();
        assert_eq!(sim.quests[&second].states.len(), 1);
        assert_eq!(sim.quests[&second].states[WELCOME].state, "completed");
        // The one who did it keeps its own state.
        load(&mut sim, 1).unwrap();
        assert_eq!(sim.quests[&1].states.len(), 1);
    }

    #[test]
    fn accept_talk_progress_and_complete_chain_updates_ready() {
        let mut sim = setup();
        complete(&mut sim, 1, "joining_the_world", 105).unwrap();
        assert_eq!(accept(&mut sim, 1, "first_savings", 105), Ok(()));
        assert_eq!(sim.quests[&1].states["first_savings"].state, "active");
        let before = view_of(&mut sim);
        assert!(!before.states["first_savings"].ready);
        assert_eq!(
            before.states["first_savings"].objectives["ask103"].progress,
            0
        );

        progress(&mut sim, 1, Cause::Talk, "103", None, 1);
        assert_eq!(sim.quests[&1].states["first_savings"].counts["ask103"], 1);
        let ready = view_of(&mut sim);
        assert!(ready.states["first_savings"].ready);
        assert!(ready.states["first_savings"].objectives["ask103"].complete);

        complete(&mut sim, 1, "first_savings", 103).unwrap();
        assert_eq!(sim.inventories[&1].bag.gold, 5005);
        assert_eq!(sim.quests[&1].states["first_savings"].state, "completed");
    }

    #[test]
    fn rejects_locked_quests_and_explains_messages_once() {
        let mut sim = setup();
        assert_eq!(
            accept(&mut sim, 1, "first_savings", 105),
            Err("You have not unlocked that quest.".to_string())
        );
        // The detail's prerequisite gate needs both quests, even after welcome.
        complete(&mut sim, 1, "joining_the_world", 105).unwrap();
        assert_eq!(
            accept(&mut sim, 1, "bottled_thunder", 1014),
            Err("You have not unlocked that quest.".to_string())
        );
        reject(
            &mut sim,
            1,
            Some("Quest menu changed. Reopen it and try again."),
        );
        let first = view_of(&mut sim);
        assert_eq!(
            first.message,
            "Quest menu changed. Reopen it and try again."
        );
        let second = view_of(&mut sim);
        assert_eq!(second.message, "");
    }

    #[test]
    fn kill_count_progress_saves_and_marks_ready() {
        let mut sim = setup();
        complete(&mut sim, 1, "joining_the_world", 105).unwrap();
        accept(&mut sim, 1, "crag_pass", 1008).unwrap();
        progress(&mut sim, 1, Cause::Kill, "bear", None, 2);
        let partial = view_of(&mut sim);
        assert_eq!(partial.states["crag_pass"].objectives["bears"].progress, 2);
        assert!(!partial.states["crag_pass"].ready);
        progress(&mut sim, 1, Cause::Kill, "bear", None, 5);
        assert_eq!(sim.quests[&1].states["crag_pass"].counts["bears"], 3);
        let ready = view_of(&mut sim);
        assert!(ready.states["crag_pass"].ready);
    }

    #[test]
    fn bag_commits_touch_quest_version_only_when_progress_changes() {
        let mut sim = setup();
        complete(&mut sim, 1, "joining_the_world", 105).unwrap();
        accept(&mut sim, 1, "bee_venom", 1009).unwrap();
        view_of(&mut sim);
        let before = sim.quests[&1].version;
        let items = sim.catalogs.items.clone();

        {
            let bag = &mut sim.inventories.get_mut(&1).unwrap().bag;
            let item = bag.mint("razor_fang", 1, 1, &items).unwrap();
            store_item(&mut bag.slots, item, BAG, &items).unwrap();
        }
        touch_inventory(&mut sim, 1);
        assert_eq!(sim.quests[&1].version, before);

        {
            let bag = &mut sim.inventories.get_mut(&1).unwrap().bag;
            let item = bag.mint("venom_extractor", 1, 1, &items).unwrap();
            store_item(&mut bag.slots, item, BAG, &items).unwrap();
        }
        touch_inventory(&mut sim, 1);
        assert_eq!(sim.quests[&1].version, before + 1);

        touch_inventory(&mut sim, 1);
        assert_eq!(sim.quests[&1].version, before + 1);
    }
}
