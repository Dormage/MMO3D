//! Validated, replaceable quest catalog.
//!
//! Player quest state lives in SQLite. This module only owns the shared
//! definitions, the revision counter, and the atomic admin save.

use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::PathBuf;
use std::sync::Mutex;

use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};

use crate::content::regions;

use crate::content::ContentError;

fn invalid<T>(message: impl Into<String>) -> Result<T, ContentError> {
    ContentError::invalid(message)
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct NpcRef {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub region: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub npc: Option<i32>,
}

impl NpcRef {
    pub fn key(&self) -> String {
        format!(
            "{}:{}",
            self.region.as_deref().unwrap_or("null"),
            self.npc
                .map(|npc| npc.to_string())
                .unwrap_or_else(|| "null".to_string())
        )
    }
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Dialogue {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub text: Option<String>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct DialogueSet {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub offer: Option<Dialogue>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub progress: Option<Dialogue>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub turnin: Option<Dialogue>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub done: Option<Dialogue>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct RewardItem {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub key: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub tier: Option<i32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub count: Option<i32>,
}

/// One random item out of the Black Market's stock.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct MarketReward {
    /// Only weapons, no tools. Otherwise it can be any gear.
    #[serde(default)]
    pub weapon: bool,
    pub lowest: i32,
    pub highest: i32,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Rewards {
    #[serde(default)]
    pub gold: i64,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub market: Vec<MarketReward>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub items: Option<Vec<Option<RewardItem>>>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Objective {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    #[serde(default, rename = "type", skip_serializing_if = "Option::is_none")]
    pub r#type: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub label: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub item: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub tier: Option<i32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub count: Option<i32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub consume: Option<bool>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub monster: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub resource: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub region: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub to: Option<NpcRef>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub quest: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub dialogue: Option<Dialogue>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct QuestDefinition {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub title: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub summary: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub active: Option<bool>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub giver: Option<NpcRef>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub turnin: Option<NpcRef>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub requires: Option<Vec<Option<String>>>,
    /// The same quest in another town. Whoever has one cannot take the other,
    /// and finishing either unlocks what needs this one.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub same_as: Option<String>,
    /// Only one character of an account does this quest and gets its reward.
    /// For the others it counts as done.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub once_per_account: bool,
    #[serde(default)]
    pub ordered: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub objectives: Option<Vec<Option<Objective>>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub rewards: Option<Rewards>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub dialogue: Option<DialogueSet>,
}

#[derive(Debug, Clone, Default)]
pub struct Refs {
    pub npcs: HashSet<String>,
    pub items: HashSet<String>,
    pub monsters: HashSet<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct VoiceEntry {
    pub quest: String,
    pub slot: String,
    pub speaker: NpcRef,
    pub text: String,
    pub runtime: String,
    pub source: String,
    pub runtime_present: bool,
    pub source_present: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct SavedQuest {
    pub ok: bool,
    pub revision: i32,
}

#[derive(Debug)]
struct CatalogData {
    root: Map<String, Value>,
    definitions: Vec<(String, QuestDefinition)>,
    revision: i32,
}

/// One validated quest library. `save_quest` swaps the whole snapshot after
/// the new file is written, matching Java's volatile root and definitions.
pub struct QuestCatalog {
    file: PathBuf,
    audio_dir: PathBuf,
    voice_source_dir: PathBuf,
    data: Mutex<CatalogData>,
}

impl QuestCatalog {
    pub fn load(
        file: impl Into<PathBuf>,
        audio_dir: impl Into<PathBuf>,
        voice_source_dir: impl Into<PathBuf>,
    ) -> Result<Self, ContentError> {
        let file = file.into();
        let text = fs::read_to_string(&file)?;
        let value: Value = serde_json::from_str(&text)?;
        let root = value.as_object().cloned().ok_or_else(|| {
            ContentError::Json("Quest catalog root must be an object.".to_string())
        })?;
        validate(&root, None)?;
        let data = install_data(root)?;
        Ok(Self {
            file,
            audio_dir: audio_dir.into(),
            voice_source_dir: voice_source_dir.into(),
            data: Mutex::new(data),
        })
    }

    pub fn revision(&self) -> i32 {
        self.data.lock().unwrap().revision
    }

    pub fn definition(&self, id: &str) -> Option<QuestDefinition> {
        self.data
            .lock()
            .unwrap()
            .definitions
            .iter()
            .find(|(key, _)| key == id)
            .map(|(_, definition)| definition.clone())
    }

    pub fn definitions(&self) -> Vec<(String, QuestDefinition)> {
        self.data.lock().unwrap().definitions.clone()
    }

    pub fn raw_quests(&self) -> Map<String, Value> {
        self.data
            .lock()
            .unwrap()
            .root
            .get("quests")
            .and_then(Value::as_object)
            .cloned()
            .unwrap_or_default()
    }

    /// Check content references against catalogs that only the running server
    /// knows: NPC layouts, item keys, and monster models.
    pub fn validate_references(&self, refs: &Refs) -> Result<(), ContentError> {
        let data = self.data.lock().unwrap();
        validate(&data.root, Some(refs))
    }

    /// Resolve one generated voice slot to its runtime audio file.
    pub fn voice_file(&self, quest: &str, slot: &str) -> Option<std::path::PathBuf> {
        self.voice_entries()
            .into_iter()
            .find(|entry| entry.quest == quest && entry.slot == slot)
            .map(|entry| self.audio_dir.join(entry.runtime))
    }

    pub fn voice_entries(&self) -> Vec<VoiceEntry> {
        let definitions = self.data.lock().unwrap().definitions.clone();
        let mut entries = Vec::new();
        for (id, quest) in definitions {
            let dialogue = quest.dialogue.as_ref();
            add_voice(
                &mut entries,
                self,
                &id,
                "offer",
                quest.giver.as_ref(),
                dialogue.and_then(|set| set.offer.as_ref()),
            );
            add_voice(
                &mut entries,
                self,
                &id,
                "progress",
                quest.giver.as_ref(),
                dialogue.and_then(|set| set.progress.as_ref()),
            );
            add_voice(
                &mut entries,
                self,
                &id,
                "turnin",
                quest.turnin.as_ref(),
                dialogue.and_then(|set| set.turnin.as_ref()),
            );
            add_voice(
                &mut entries,
                self,
                &id,
                "done",
                quest.turnin.as_ref(),
                dialogue.and_then(|set| set.done.as_ref()),
            );
            for objective in quest
                .objectives
                .as_ref()
                .into_iter()
                .flat_map(|objectives| objectives.iter().flatten())
            {
                let Some(dialogue) = objective.dialogue.as_ref() else {
                    continue;
                };
                let Some(objective_id) = objective.id.as_deref() else {
                    continue;
                };
                add_voice(
                    &mut entries,
                    self,
                    &id,
                    &format!("objective_{objective_id}"),
                    objective.to.as_ref(),
                    Some(dialogue),
                );
            }
        }
        entries
    }

    /// Validate, write, and install one quest. The revision check and active
    /// player structural lock match Java `QuestCatalog.saveQuest`.
    pub fn save_quest(
        &self,
        id: &str,
        quest: Option<&Map<String, Value>>,
        expected_revision: i32,
        refs: &Refs,
        active_players: i64,
    ) -> Result<SavedQuest, ContentError> {
        let mut data = self.data.lock().unwrap();
        if expected_revision != data.revision {
            return invalid("Quest library changed. Reload and try again.");
        }
        let Some(quest) = quest else {
            return invalid("Missing quest.");
        };

        let mut candidate = data.root.clone();
        let quests = candidate
            .get_mut("quests")
            .and_then(Value::as_object_mut)
            .ok_or_else(|| {
                ContentError::Invalid("Quest library needs a quests object.".to_string())
            })?;
        let existing = data.definitions.iter().any(|(key, _)| key == id);
        if quests.contains_key(id) && !existing {
            return invalid("Quest already exists.");
        }
        if !existing {
            let fresh: QuestDefinition = serde_json::from_value(Value::Object(quest.clone()))?;
            let ids: HashSet<&str> = data
                .definitions
                .iter()
                .map(|(key, _)| key.as_str())
                .collect();
            validate_definition(id, Some(&fresh), |candidate| ids.contains(candidate))?;
        }
        quests.insert(id.to_string(), Value::Object(quest.clone()));
        let revision = data.revision + 1;
        candidate.insert("revision".to_string(), Value::from(revision));
        validate(&candidate, Some(refs))?;

        if existing && active_players > 0 {
            let old = data
                .definitions
                .iter()
                .find(|(key, _)| key == id)
                .map(|(_, definition)| definition);
            let new = candidate
                .get("quests")
                .and_then(Value::as_object)
                .and_then(|quests| quests.get(id))
                .cloned()
                .ok_or_else(|| ContentError::Invalid("Missing quest.".to_string()))?;
            let new: QuestDefinition = serde_json::from_value(new)?;
            if let Some(old) = old
                && signature(old)? != signature(&new)?
            {
                return invalid(
                    "Players have this quest active. Edit dialogue/text, or archive it and create a new quest.",
                );
            }
        }

        let absolute = if self.file.is_absolute() {
            self.file.clone()
        } else {
            std::env::current_dir()?.join(&self.file)
        };
        let parent = absolute.parent().ok_or_else(|| {
            ContentError::Invalid("Quest file has no parent directory.".to_string())
        })?;
        fs::create_dir_all(parent)?;
        let name = absolute
            .file_name()
            .ok_or_else(|| ContentError::Invalid("Quest file has no name.".to_string()))?;
        let temp = absolute.with_file_name(format!("{}.tmp", name.to_string_lossy()));
        let text = format!(
            "{}\n",
            serde_json::to_string_pretty(&Value::Object(candidate.clone()))?
        );
        fs::write(&temp, text)?;
        fs::rename(&temp, &absolute)?;

        let installed = install_data(candidate)?;
        *data = installed;
        Ok(SavedQuest { ok: true, revision })
    }
}

fn add_voice(
    entries: &mut Vec<VoiceEntry>,
    catalog: &QuestCatalog,
    quest: &str,
    slot: &str,
    speaker: Option<&NpcRef>,
    dialogue: Option<&Dialogue>,
) {
    let relative = voice_path(quest, slot);
    let source = relative.replace(".ogg", ".wav");
    entries.push(VoiceEntry {
        quest: quest.to_string(),
        slot: slot.to_string(),
        speaker: speaker.cloned().unwrap_or_default(),
        text: dialogue
            .and_then(|dialogue| dialogue.text.clone())
            .unwrap_or_default(),
        runtime_present: catalog.audio_dir.join(&relative).is_file(),
        source_present: catalog.voice_source_dir.join(&source).is_file(),
        runtime: relative,
        source,
    });
}

pub fn required_count(objective: &Objective) -> i32 {
    objective.count.unwrap_or(1)
}

pub fn required_tier(item: &RewardItem) -> i32 {
    item.tier.unwrap_or(1)
}

pub fn voice_path(quest: &str, slot: &str) -> String {
    format!("quests/{quest}/{slot}.ogg")
}

fn install_data(root: Map<String, Value>) -> Result<CatalogData, ContentError> {
    let revision = root
        .get("revision")
        .and_then(Value::as_i64)
        .ok_or_else(|| ContentError::Invalid("Quest revision is missing.".to_string()))?;
    let revision = i32::try_from(revision).map_err(|_| {
        ContentError::Json("Quest revision is outside the integer range.".to_string())
    })?;
    let parsed = parse_definitions(&root)?;
    let definitions = parsed
        .into_iter()
        .map(|(id, definition)| match definition {
            Some(definition) => Ok((id, definition)),
            None => Err(ContentError::Invalid(format!("Quest {id} is empty."))),
        })
        .collect::<Result<Vec<_>, _>>()?;
    Ok(CatalogData {
        root,
        definitions,
        revision,
    })
}

fn parse_definitions(
    root: &Map<String, Value>,
) -> Result<Vec<(String, Option<QuestDefinition>)>, ContentError> {
    let quests = root
        .get("quests")
        .and_then(Value::as_object)
        .ok_or_else(|| ContentError::Invalid("Quest library needs a quests object.".to_string()))?;
    let mut definitions = Vec::with_capacity(quests.len());
    for (id, value) in quests {
        let definition: Option<QuestDefinition> = serde_json::from_value(value.clone())?;
        definitions.push((id.clone(), definition));
    }
    Ok(definitions)
}

fn validate(root: &Map<String, Value>, refs: Option<&Refs>) -> Result<(), ContentError> {
    if root.get("schema").and_then(Value::as_i64) != Some(1) {
        return invalid("Quest schema must be version 1.");
    }
    if root
        .get("revision")
        .and_then(Value::as_i64)
        .is_none_or(|revision| revision < 0)
    {
        return invalid("Quest revision is missing.");
    }
    if !root.get("quests").is_some_and(Value::is_object) {
        return invalid("Quest library needs a quests object.");
    }
    let definitions = parse_definitions(root)?;
    if definitions.is_empty() {
        return invalid("Add at least one quest.");
    }
    let ids: HashSet<&str> = definitions.iter().map(|(id, _)| id.as_str()).collect();
    for (id, definition) in &definitions {
        validate_definition(id, definition.as_ref(), |candidate| ids.contains(candidate))?;
    }
    check_cycles(&definitions)?;
    if let Some(refs) = refs {
        check_references(&definitions, refs)?;
    }
    Ok(())
}

fn validate_definition<F>(
    id: &str,
    definition: Option<&QuestDefinition>,
    has_quest: F,
) -> Result<(), ContentError>
where
    F: Fn(&str) -> bool,
{
    if !valid_key(id, 64) {
        return invalid("Quest IDs use lower-case letters, numbers and underscores.");
    }
    let Some(definition) = definition else {
        return invalid(format!("Quest {id} is empty."));
    };
    text("Quest title", definition.title.as_deref(), 120)?;
    text("Quest summary", definition.summary.as_deref(), 500)?;
    if definition.active.is_none() {
        return invalid(format!("Quest {id} needs active true or false."));
    }
    npc("Quest giver", definition.giver.as_ref())?;
    npc("Quest turn-in", definition.turnin.as_ref())?;
    let Some(requires) = definition.requires.as_ref() else {
        return invalid(format!("Quest {id} needs a requires list."));
    };
    for required in requires {
        let known = required.as_deref().is_some_and(&has_quest);
        if required.as_deref() == Some(id) || !known {
            return invalid(format!(
                "Unknown prerequisite: {}",
                required.as_deref().unwrap_or("null")
            ));
        }
    }
    let Some(objectives) = definition.objectives.as_ref() else {
        return invalid(format!("Quest {id} needs objectives."));
    };
    if objectives.is_empty() {
        return invalid(format!("Quest {id} needs objectives."));
    }
    if objectives.len() > 20 {
        return invalid("A quest can have at most 20 objectives.");
    }
    let mut seen = HashSet::new();
    for objective in objectives {
        let Some(objective) = objective else {
            return invalid("Objective IDs must be unique lower-case names.");
        };
        let Some(objective_id) = objective.id.as_deref() else {
            return invalid("Objective IDs must be unique lower-case names.");
        };
        if !valid_key(objective_id, 48) || !seen.insert(objective_id.to_string()) {
            return invalid("Objective IDs must be unique lower-case names.");
        }
        text("Objective label", objective.label.as_deref(), 160)?;
        let Some(kind) = objective.r#type.as_deref() else {
            return invalid(format!("Objective {objective_id} needs a type."));
        };
        match kind {
            "collect" => {
                item(
                    objective_id,
                    objective.item.as_deref(),
                    objective.tier,
                    true,
                )?;
                positive(objective.count, "Collect count")?;
            }
            "kill" => {
                required_value(
                    objective.monster.as_deref(),
                    "Kill objective needs a monster.",
                )?;
                positive(objective.count, "Kill count")?;
                region(objective.region.as_deref())?;
            }
            "deliver" => {
                npc("Deliver target", objective.to.as_ref())?;
                if objective.item.is_some() {
                    item(
                        objective_id,
                        objective.item.as_deref(),
                        objective.tier,
                        true,
                    )?;
                }
                if objective.count.is_some() {
                    positive(objective.count, "Deliver count")?;
                }
            }
            "craft" => {
                item(
                    objective_id,
                    objective.item.as_deref(),
                    objective.tier,
                    true,
                )?;
                positive(objective.count, "Craft count")?;
            }
            "gather" => {
                if !matches!(objective.resource.as_deref(), Some("wood" | "ore")) {
                    return invalid("Gather resource must be wood or ore.");
                }
                positive(objective.count, "Gather count")?;
                region(objective.region.as_deref())?;
            }
            "talk" => npc("Talk target", objective.to.as_ref())?,
            "quest" => {
                if objective.quest.is_none()
                    || objective.quest.as_deref() == Some(id)
                    || !objective.quest.as_deref().is_some_and(&has_quest)
                {
                    return invalid("Quest objective must target another quest.");
                }
            }
            other => return invalid(format!("Unknown objective type: {other}")),
        }
        if let Some(objective_dialogue) = objective.dialogue.as_ref() {
            if !matches!(kind, "talk" | "deliver") {
                return invalid("Only talk and deliver objectives can have dialogue.");
            }
            dialogue("Objective dialogue", Some(objective_dialogue))?;
        }
    }
    let Some(rewards) = definition.rewards.as_ref() else {
        return invalid(format!("Quest {id} needs rewards."));
    };
    if !(0..=1_000_000).contains(&rewards.gold) {
        return invalid("Gold reward is outside the supported range.");
    }
    let reward_items: &[Option<RewardItem>] = rewards.items.as_deref().unwrap_or(&[]);
    if reward_items.len() > 20 {
        return invalid("A quest can give at most 20 item stacks.");
    }
    if rewards.market.len() > 5 {
        return invalid("A quest can give at most 5 items from the Black Market.");
    }
    for reward in &rewards.market {
        if !(1..=reward.highest).contains(&reward.lowest) || reward.highest > 6 {
            return invalid("Black Market rewards need tiers from 1 to 6, the lower one first.");
        }
    }
    if let Some(twin) = definition.same_as.as_deref()
        && (twin == id || !has_quest(twin))
    {
        return invalid("The same quest in another town must exist.");
    }
    for reward in reward_items {
        let Some(reward) = reward else {
            return invalid("Reward item is empty.");
        };
        required_value(reward.key.as_deref(), "Reward item needs a key.")?;
        positive(reward.count, "Reward count")?;
        item_tier(reward.tier)?;
    }
    let Some(dialogue_set) = definition.dialogue.as_ref() else {
        return invalid(format!("Quest {id} needs all four dialogue phases."));
    };
    dialogue("Offer dialogue", dialogue_set.offer.as_ref())?;
    dialogue("Progress dialogue", dialogue_set.progress.as_ref())?;
    dialogue("Turn-in dialogue", dialogue_set.turnin.as_ref())?;
    dialogue("Done dialogue", dialogue_set.done.as_ref())?;
    Ok(())
}

fn check_cycles(definitions: &[(String, Option<QuestDefinition>)]) -> Result<(), ContentError> {
    let all: HashMap<&str, &QuestDefinition> = definitions
        .iter()
        .filter_map(|(id, definition)| {
            definition
                .as_ref()
                .map(|definition| (id.as_str(), definition))
        })
        .collect();
    let mut visiting = HashSet::new();
    let mut done = HashSet::new();
    for (id, _) in definitions {
        visit(id, &all, &mut visiting, &mut done)?;
    }
    Ok(())
}

fn visit(
    id: &str,
    all: &HashMap<&str, &QuestDefinition>,
    visiting: &mut HashSet<String>,
    done: &mut HashSet<String>,
) -> Result<(), ContentError> {
    if done.contains(id) {
        return Ok(());
    }
    if !visiting.insert(id.to_string()) {
        return invalid(format!("Quest prerequisites form a cycle at {id}."));
    }
    if let Some(definition) = all.get(id)
        && let Some(requires) = definition.requires.as_ref()
    {
        for required in requires.iter().flatten() {
            visit(required, all, visiting, done)?;
        }
    }
    visiting.remove(id);
    done.insert(id.to_string());
    Ok(())
}

fn check_references(
    definitions: &[(String, Option<QuestDefinition>)],
    refs: &Refs,
) -> Result<(), ContentError> {
    for (_, definition) in definitions {
        let Some(definition) = definition.as_ref() else {
            continue;
        };
        reference(&refs.npcs, definition.giver.as_ref(), "NPC")?;
        reference(&refs.npcs, definition.turnin.as_ref(), "NPC")?;
        for objective in definition
            .objectives
            .as_ref()
            .into_iter()
            .flat_map(|objectives| objectives.iter().flatten())
        {
            if objective.to.is_some() {
                reference(&refs.npcs, objective.to.as_ref(), "NPC")?;
            }
            let is_item_type = matches!(
                objective.r#type.as_deref(),
                Some("collect" | "deliver" | "craft")
            );
            if is_item_type
                && let Some(item) = objective.item.as_deref()
                && !refs.items.contains(item)
            {
                return invalid(format!("Unknown item: {item}"));
            }
            if objective.r#type.as_deref() == Some("kill") {
                let monster = objective.monster.as_deref().unwrap_or("null");
                if !refs.monsters.contains(monster) {
                    return invalid(format!("Unknown monster: {monster}"));
                }
            }
        }
        for reward in definition
            .rewards
            .as_ref()
            .and_then(|rewards| rewards.items.as_deref())
            .into_iter()
            .flat_map(|items| items.iter().flatten())
        {
            let key = reward.key.as_deref().unwrap_or("null");
            if !refs.items.contains(key) {
                return invalid(format!("Unknown reward item: {key}"));
            }
        }
    }
    Ok(())
}

fn reference(
    known: &HashSet<String>,
    reference: Option<&NpcRef>,
    kind: &str,
) -> Result<(), ContentError> {
    match reference {
        Some(reference) if known.contains(&reference.key()) => Ok(()),
        Some(reference) => invalid(format!("Unknown {kind}: {}", reference.key())),
        None => invalid(format!("Unknown {kind}: none")),
    }
}

fn signature(definition: &QuestDefinition) -> Result<Value, ContentError> {
    let mut normalized = definition.clone();
    normalized.title = None;
    normalized.summary = None;
    normalized.active = None;
    normalized.dialogue = None;
    if let Some(objectives) = normalized.objectives.as_mut() {
        for objective in objectives.iter_mut().flatten() {
            objective.label = None;
            objective.dialogue = None;
        }
    }
    Ok(serde_json::to_value(&normalized)?)
}

fn npc(label: &str, reference: Option<&NpcRef>) -> Result<(), ContentError> {
    let valid = reference.is_some_and(|reference| {
        reference
            .region
            .as_deref()
            .is_some_and(|region| regions::ALL.contains(&region))
            && reference.npc.is_some_and(|npc| npc > 0)
    });
    if !valid {
        return invalid(format!("{label} needs a region and NPC."));
    }
    Ok(())
}

fn item(
    objective: &str,
    key: Option<&str>,
    tier: Option<i32>,
    required: bool,
) -> Result<(), ContentError> {
    if required && key.is_none_or(|key| key.trim().is_empty()) {
        return invalid(format!("Objective {objective} needs an item."));
    }
    if let Some(key) = key
        && !valid_key(key, 64)
    {
        return invalid(format!("Invalid item key: {key}"));
    }
    item_tier(tier)
}

fn item_tier(tier: Option<i32>) -> Result<(), ContentError> {
    if let Some(tier) = tier
        && !(1..=6).contains(&tier)
    {
        return invalid("Item tier must be 1–6.");
    }
    Ok(())
}

fn region(region: Option<&str>) -> Result<(), ContentError> {
    if let Some(region) = region
        && !regions::ALL.contains(&region)
    {
        return invalid(format!("Unknown region: {region}"));
    }
    Ok(())
}

fn positive(count: Option<i32>, label: &str) -> Result<(), ContentError> {
    if !count.is_some_and(|count| (1..=999).contains(&count)) {
        return invalid(format!("{label} must be 1–999."));
    }
    Ok(())
}

fn required_value(value: Option<&str>, message: &str) -> Result<(), ContentError> {
    if value.is_none_or(|value| value.trim().is_empty()) {
        return invalid(message);
    }
    Ok(())
}

fn text(label: &str, value: Option<&str>, max: usize) -> Result<(), ContentError> {
    if value.is_none_or(|value| value.trim().is_empty() || value.encode_utf16().count() > max) {
        return invalid(format!("{label} is required (max {max} characters)."));
    }
    Ok(())
}

fn dialogue(label: &str, dialogue: Option<&Dialogue>) -> Result<(), ContentError> {
    let Some(dialogue) = dialogue else {
        return invalid(format!("{label} is required."));
    };
    text(label, dialogue.text.as_deref(), 600)?;
    if dialogue
        .text
        .as_deref()
        .is_some_and(|text| text.contains('{') || text.contains('}'))
    {
        return invalid(format!(
            "{label} cannot contain placeholders; it is recorded once."
        ));
    }
    Ok(())
}

fn valid_key(value: &str, max: usize) -> bool {
    (1..=max).contains(&value.len())
        && value
            .bytes()
            .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'_')
}

#[cfg(test)]
mod tests {
    use super::*;

    const FILE: &str = r#"{
      "schema":1,"revision":1,"quests":{
        "collect_quest":{"title":"Collect","summary":"Bring two guards.","active":true,
          "giver":{"region":"town","npc":106},"turnin":{"region":"town","npc":106},"requires":[],"ordered":false,
          "objectives":[{"id":"guards","type":"collect","label":"Bring 2 guards","item":"straight_guard","count":2,"consume":true}],
          "rewards":{"gold":0,"items":[]},"dialogue":{"offer":{"text":"Bring guards."},"progress":{"text":"More guards."},"turnin":{"text":"Good."},"done":{"text":"Done."}}},
        "talk_chain":{"title":"Talk chain","summary":"Ask the banker, then report back.","active":true,
          "giver":{"region":"town","npc":106},"turnin":{"region":"town","npc":106},"requires":[],"ordered":true,
          "objectives":[
            {"id":"ask","type":"talk","label":"Ask the banker","to":{"region":"town","npc":103},"dialogue":{"text":"The banker knows something."}},
            {"id":"report","type":"deliver","label":"Report to the Hunter","to":{"region":"town","npc":106}}],
          "rewards":{"gold":0,"items":[]},"dialogue":{"offer":{"text":"Ask around."},"progress":{"text":"Back again?"},"turnin":{"text":"Good."},"done":{"text":"Done."}}},
        "follow_up":{"title":"Follow up","summary":"Finish the chain first.","active":true,
          "giver":{"region":"town","npc":106},"turnin":{"region":"town","npc":106},"requires":[],"ordered":false,
          "objectives":[{"id":"chain","type":"quest","label":"Finish the talk chain","quest":"talk_chain"}],
          "rewards":{"gold":0,"items":[]},"dialogue":{"offer":{"text":"One more thing."},"progress":{"text":"Not yet."},"turnin":{"text":"Good."},"done":{"text":"Done."}}},
        "reward_full":{"title":"Reward full","summary":"Test a failed reward.","active":true,
          "giver":{"region":"town","npc":106},"turnin":{"region":"town","npc":106},"requires":[],"ordered":false,
          "objectives":[{"id":"chat","type":"talk","label":"Talk to the banker","to":{"region":"town","npc":103}}],
          "rewards":{"gold":0,"items":[{"key":"arming_sword","tier":1,"count":1}]},
          "dialogue":{"offer":{"text":"Have a word."},"progress":{"text":"Another word."},"turnin":{"text":"Have a sword."},"done":{"text":"Done."}}}
      }
    }"#;

    fn refs() -> Refs {
        Refs {
            npcs: ["town:103", "town:106", "town:107"]
                .into_iter()
                .map(String::from)
                .collect(),
            items: ["straight_guard", "arming_sword"]
                .into_iter()
                .map(String::from)
                .collect(),
            monsters: HashSet::new(),
        }
    }

    fn write_catalog(directory: &std::path::Path, text: &str) -> PathBuf {
        let file = directory.join("quests.json");
        fs::write(&file, text).unwrap();
        file
    }

    fn load(directory: &std::path::Path, text: &str) -> QuestCatalog {
        let file = write_catalog(directory, text);
        QuestCatalog::load(file, directory.join("audio"), directory.join("voice")).unwrap()
    }

    fn message<T>(result: Result<T, ContentError>) -> String {
        match result {
            Ok(_) => panic!("expected a quest error"),
            Err(error) => error.to_string(),
        }
    }

    #[test]
    fn loads_definitions_and_voice_slots_in_file_order() {
        let directory = tempfile::tempdir().unwrap();
        let file = write_catalog(directory.path(), FILE);
        let audio = directory.path().join("audio");
        fs::create_dir_all(audio.join("quests/talk_chain")).unwrap();
        fs::write(audio.join("quests/talk_chain/objective_ask.ogg"), b"voice").unwrap();
        let catalog = QuestCatalog::load(file, &audio, directory.path().join("voice")).unwrap();
        assert_eq!(catalog.revision(), 1);
        let definitions = catalog.definitions();
        assert_eq!(
            definitions
                .iter()
                .map(|(id, _)| id.as_str())
                .collect::<Vec<_>>(),
            ["collect_quest", "talk_chain", "follow_up", "reward_full"]
        );
        assert_eq!(
            catalog
                .definition("collect_quest")
                .unwrap()
                .title
                .as_deref(),
            Some("Collect")
        );
        let entries = catalog.voice_entries();
        assert!(entries.iter().any(|entry| {
            entry.quest == "collect_quest"
                && entry.slot == "offer"
                && entry.runtime == "quests/collect_quest/offer.ogg"
                && entry.source == "quests/collect_quest/offer.wav"
        }));
        let objective = entries
            .iter()
            .find(|entry| entry.quest == "talk_chain" && entry.slot == "objective_ask")
            .unwrap();
        assert_eq!(objective.speaker.key(), "town:103");
        assert_eq!(objective.text, "The banker knows something.");
        assert!(objective.runtime_present);
        assert!(!objective.source_present);
        catalog.validate_references(&refs()).unwrap();
    }

    #[test]
    fn validation_reports_java_messages() {
        let directory = tempfile::tempdir().unwrap();
        let mut cyclic: Value = serde_json::from_str(FILE).unwrap();
        cyclic["quests"]["talk_chain"]["requires"] = Value::Array(vec![Value::from("follow_up")]);
        cyclic["quests"]["follow_up"]["requires"] = Value::Array(vec![Value::from("talk_chain")]);
        let cases: Vec<(String, &str)> = vec![
            (
                r#"{"schema":2,"revision":1,"quests":{"a":{}}}"#.to_string(),
                "Quest schema must be version 1.",
            ),
            (
                r#"{"schema":1,"quests":{"a":{}}}"#.to_string(),
                "Quest revision is missing.",
            ),
            (
                r#"{"schema":1,"revision":1,"quests":{}}"#.to_string(),
                "Add at least one quest.",
            ),
            (
                cyclic.to_string(),
                "Quest prerequisites form a cycle at talk_chain.",
            ),
            (
                FILE.replacen(
                    r#""type":"talk""#,
                    r#""type":"collect","item":"x","count":1,"dialogue":{"text":"bad"}"#,
                    1,
                ),
                "Only talk and deliver objectives can have dialogue.",
            ),
            (
                FILE.replace("Bring guards.", "Bring {guards}."),
                "Offer dialogue cannot contain placeholders; it is recorded once.",
            ),
        ];
        for (text, expected) in cases {
            let file = write_catalog(directory.path(), &text);
            let error = QuestCatalog::load(file, directory.path(), directory.path())
                .err()
                .expect("catalog should fail")
                .to_string();
            assert_eq!(error, expected);
        }
        let file = write_catalog(directory.path(), FILE);
        let catalog = QuestCatalog::load(file, directory.path(), directory.path()).unwrap();
        let mut missing = refs();
        missing.items.remove("straight_guard");
        assert_eq!(
            message(catalog.validate_references(&missing)),
            "Unknown item: straight_guard"
        );
        let mut unknown_npc = refs();
        unknown_npc.npcs.remove("town:103");
        assert_eq!(
            message(catalog.validate_references(&unknown_npc)),
            "Unknown NPC: town:103"
        );
    }

    #[test]
    fn saves_text_changes_and_locks_active_structure() {
        let directory = tempfile::tempdir().unwrap();
        let catalog = load(directory.path(), FILE);
        let mut renamed = catalog.raw_quests()["reward_full"]
            .as_object()
            .unwrap()
            .clone();
        renamed.insert("title".to_string(), Value::from("Renamed reward test"));
        let saved = catalog
            .save_quest("reward_full", Some(&renamed), 1, &refs(), 1)
            .unwrap();
        assert_eq!(saved.revision, 2);
        assert_eq!(
            catalog.definition("reward_full").unwrap().title.as_deref(),
            Some("Renamed reward test")
        );
        let persisted: Value = serde_json::from_str(
            &fs::read_to_string(directory.path().join("quests.json")).unwrap(),
        )
        .unwrap();
        assert_eq!(persisted["revision"], 2);
        assert_eq!(
            persisted["quests"]["reward_full"]["title"],
            "Renamed reward test"
        );

        let mut structural = catalog.raw_quests()["reward_full"]
            .as_object()
            .unwrap()
            .clone();
        structural
            .get_mut("objectives")
            .unwrap()
            .as_array_mut()
            .unwrap()[0]
            .as_object_mut()
            .unwrap()
            .insert("id".to_string(), Value::from("other"));
        assert!(
            message(catalog.save_quest("reward_full", Some(&structural), 2, &refs(), 1))
                .contains("Players have this quest active")
        );
        assert_eq!(catalog.revision(), 2);
        let mut archived = catalog.raw_quests()["reward_full"]
            .as_object()
            .unwrap()
            .clone();
        archived.insert("active".to_string(), Value::from(false));
        assert_eq!(
            catalog
                .save_quest("reward_full", Some(&archived), 2, &refs(), 1)
                .unwrap()
                .revision,
            3
        );
        assert_eq!(
            catalog.raw_quests().keys().collect::<Vec<_>>(),
            ["collect_quest", "talk_chain", "follow_up", "reward_full"]
        );
        assert_eq!(
            message(catalog.save_quest("reward_full", Some(&archived), 2, &refs(), 0)),
            "Quest library changed. Reload and try again."
        );
    }

    #[test]
    fn new_quests_are_validated_before_they_enter_the_library() {
        let directory = tempfile::tempdir().unwrap();
        let catalog = load(directory.path(), FILE);
        let mut quest = catalog.raw_quests()["collect_quest"]
            .as_object()
            .unwrap()
            .clone();
        quest.insert("title".to_string(), Value::from("Second collect"));
        quest.insert("requires".to_string(), Value::from(Vec::<String>::new()));
        let saved = catalog
            .save_quest("second_collect", Some(&quest), 1, &refs(), 0)
            .unwrap();
        assert_eq!(saved.revision, 2);
        assert!(catalog.definition("second_collect").is_some());
        assert_eq!(catalog.raw_quests().len(), 5);

        let before = catalog.revision();
        let mut broken = quest;
        broken.insert("title".to_string(), Value::from(" "));
        assert_eq!(
            message(catalog.save_quest(
                "third_collect",
                Some(&broken),
                catalog.revision(),
                &refs(),
                0
            )),
            "Quest title is required (max 120 characters)."
        );
        assert_eq!(catalog.revision(), before);
    }

    #[test]
    fn counts_and_tiers_use_the_java_defaults() {
        let objective = Objective::default();
        assert_eq!(required_count(&objective), 1);
        assert_eq!(required_tier(&RewardItem::default()), 1);
        assert_eq!(voice_path("a", "offer"), "quests/a/offer.ogg");
    }

    #[test]
    fn checked_in_quest_catalog_loads() {
        let root = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
        let catalog = QuestCatalog::load(
            root.join("../data/quests.json"),
            root.join("../assets/audio"),
            root.join("../voice_source"),
        )
        .unwrap();
        assert_eq!(catalog.revision(), 3);
        assert_eq!(catalog.definitions().len(), 9);
        assert!(catalog.definition("bee_venom").unwrap().ordered);
        assert!(!catalog.voice_entries().is_empty());
    }
}
