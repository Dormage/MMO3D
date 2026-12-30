//! `QUEST_UPDATE`: quest definitions, available quests, and progress.

use indexmap::IndexMap;

use crate::content::quests::{
    Dialogue, DialogueSet, NpcRef, Objective, QuestDefinition, RewardItem, Rewards,
};
use crate::protocol::binary::Writer;
use crate::protocol::{MessageType, ProtocolError};

use super::{NetEncodable, write_binary};

#[derive(Debug, Clone)]
pub struct QuestUpdate {
    pub revision: i32,
    pub definitions: IndexMap<String, QuestDefinition>,
    pub available: Vec<String>,
    pub states: IndexMap<String, QuestState>,
    pub message: String,
}

#[derive(Debug, Clone)]
pub struct QuestState {
    pub state: String,
    pub ready: bool,
    pub completed_at: i64,
    pub objectives: IndexMap<String, ObjectiveState>,
}

#[derive(Debug, Clone)]
pub struct ObjectiveState {
    pub count: i32,
    pub progress: i32,
    pub complete: bool,
}

impl NetEncodable for QuestUpdate {
    fn message_type(&self) -> MessageType {
        MessageType::QuestUpdate
    }

    fn write_payload(&self, out: &mut Vec<u8>) -> Result<(), ProtocolError> {
        write_binary(out, |writer| {
            writer.write_i32(self.revision);
            writer.write_u16_list_len(self.definitions.len())?;
            for (id, definition) in &self.definitions {
                writer.write_string(id)?;
                write_definition(writer, definition)?;
            }
            writer.write_u16_list_len(self.available.len())?;
            for id in &self.available {
                writer.write_string(id)?;
            }
            writer.write_u16_list_len(self.states.len())?;
            for (id, state) in &self.states {
                writer.write_string(id)?;
                write_state(writer, state)?;
            }
            writer.write_string(&self.message)?;
            Ok(())
        })
    }
}

fn write_definition(
    writer: &mut Writer,
    definition: &QuestDefinition,
) -> Result<(), ProtocolError> {
    let mut flags = 0u16;
    if definition.title.is_some() {
        flags |= 1;
    }
    if definition.summary.is_some() {
        flags |= 2;
    }
    if definition.active.is_some() {
        flags |= 4;
    }
    if definition.giver.is_some() {
        flags |= 8;
    }
    if definition.turnin.is_some() {
        flags |= 16;
    }
    if definition.requires.is_some() {
        flags |= 32;
    }
    if definition.objectives.is_some() {
        flags |= 64;
    }
    if definition.rewards.is_some() {
        flags |= 128;
    }
    if definition.dialogue.is_some() {
        flags |= 256;
    }
    let market = definition.rewards.as_ref().map(|it| &it.market);
    let market = market.filter(|it| !it.is_empty());
    if market.is_some() {
        flags |= 512;
    }
    writer.write_u16(flags);
    writer.write_u8(u8::from(definition.ordered));
    if let Some(title) = &definition.title {
        writer.write_string(title)?;
    }
    if let Some(summary) = &definition.summary {
        writer.write_string(summary)?;
    }
    if let Some(active) = definition.active {
        writer.write_u8(u8::from(active));
    }
    if let Some(giver) = &definition.giver {
        write_npc_ref(writer, giver)?;
    }
    if let Some(turnin) = &definition.turnin {
        write_npc_ref(writer, turnin)?;
    }
    if let Some(requires) = &definition.requires {
        writer.write_u16_list_len(requires.len())?;
        for requirement in requires {
            match requirement {
                Some(requirement) => {
                    writer.write_u8(1);
                    writer.write_string(requirement)?;
                }
                None => writer.write_u8(0),
            }
        }
    }
    if let Some(objectives) = &definition.objectives {
        writer.write_u16_list_len(objectives.len())?;
        for objective in objectives {
            match objective {
                Some(objective) => {
                    writer.write_u8(1);
                    write_objective(writer, objective)?;
                }
                None => writer.write_u8(0),
            }
        }
    }
    if let Some(rewards) = &definition.rewards {
        write_rewards(writer, rewards)?;
    }
    if let Some(dialogue) = &definition.dialogue {
        write_dialogue_set(writer, dialogue)?;
    }
    if let Some(market) = market {
        writer.write_u16_list_len(market.len())?;
        for reward in market {
            writer.write_u8(u8::from(reward.weapon));
            writer.write_i32(reward.lowest);
            writer.write_i32(reward.highest);
        }
    }
    Ok(())
}

fn write_npc_ref(writer: &mut Writer, reference: &NpcRef) -> Result<(), ProtocolError> {
    let mut flags = 0u8;
    if reference.region.is_some() {
        flags |= 1;
    }
    if reference.npc.is_some() {
        flags |= 2;
    }
    writer.write_u8(flags);
    if let Some(region) = &reference.region {
        writer.write_string(region)?;
    }
    if let Some(npc) = reference.npc {
        writer.write_i32(npc);
    }
    Ok(())
}

fn write_objective(writer: &mut Writer, objective: &Objective) -> Result<(), ProtocolError> {
    let mut flags = 0u16;
    if objective.id.is_some() {
        flags |= 1;
    }
    if objective.r#type.is_some() {
        flags |= 2;
    }
    if objective.label.is_some() {
        flags |= 4;
    }
    if objective.item.is_some() {
        flags |= 8;
    }
    if objective.tier.is_some() {
        flags |= 16;
    }
    if objective.count.is_some() {
        flags |= 32;
    }
    if objective.consume.is_some() {
        flags |= 64;
    }
    if objective.monster.is_some() {
        flags |= 128;
    }
    if objective.resource.is_some() {
        flags |= 256;
    }
    if objective.region.is_some() {
        flags |= 512;
    }
    if objective.to.is_some() {
        flags |= 1024;
    }
    if objective.quest.is_some() {
        flags |= 2048;
    }
    if objective.dialogue.is_some() {
        flags |= 4096;
    }
    writer.write_u16(flags);
    if let Some(id) = &objective.id {
        writer.write_string(id)?;
    }
    if let Some(kind) = &objective.r#type {
        writer.write_string(kind)?;
    }
    if let Some(label) = &objective.label {
        writer.write_string(label)?;
    }
    if let Some(item) = &objective.item {
        writer.write_string(item)?;
    }
    if let Some(tier) = objective.tier {
        writer.write_i32(tier);
    }
    if let Some(count) = objective.count {
        writer.write_i32(count);
    }
    if let Some(consume) = objective.consume {
        writer.write_u8(u8::from(consume));
    }
    if let Some(monster) = &objective.monster {
        writer.write_string(monster)?;
    }
    if let Some(resource) = &objective.resource {
        writer.write_string(resource)?;
    }
    if let Some(region) = &objective.region {
        writer.write_string(region)?;
    }
    if let Some(reference) = &objective.to {
        write_npc_ref(writer, reference)?;
    }
    if let Some(quest) = &objective.quest {
        writer.write_string(quest)?;
    }
    if let Some(dialogue) = &objective.dialogue {
        write_dialogue(writer, dialogue)?;
    }
    Ok(())
}

fn write_rewards(writer: &mut Writer, rewards: &Rewards) -> Result<(), ProtocolError> {
    writer.write_i64(rewards.gold);
    match &rewards.items {
        Some(items) => {
            writer.write_u8(1);
            writer.write_u16_list_len(items.len())?;
            for item in items {
                match item {
                    Some(item) => {
                        writer.write_u8(1);
                        write_reward_item(writer, item)?;
                    }
                    None => writer.write_u8(0),
                }
            }
        }
        None => writer.write_u8(0),
    }
    Ok(())
}

fn write_reward_item(writer: &mut Writer, item: &RewardItem) -> Result<(), ProtocolError> {
    let mut flags = 0u8;
    if item.key.is_some() {
        flags |= 1;
    }
    if item.tier.is_some() {
        flags |= 2;
    }
    if item.count.is_some() {
        flags |= 4;
    }
    writer.write_u8(flags);
    if let Some(key) = &item.key {
        writer.write_string(key)?;
    }
    if let Some(tier) = item.tier {
        writer.write_i32(tier);
    }
    if let Some(count) = item.count {
        writer.write_i32(count);
    }
    Ok(())
}

fn write_dialogue_set(writer: &mut Writer, set: &DialogueSet) -> Result<(), ProtocolError> {
    let mut flags = 0u8;
    if set.offer.is_some() {
        flags |= 1;
    }
    if set.progress.is_some() {
        flags |= 2;
    }
    if set.turnin.is_some() {
        flags |= 4;
    }
    if set.done.is_some() {
        flags |= 8;
    }
    writer.write_u8(flags);
    if let Some(dialogue) = &set.offer {
        write_dialogue(writer, dialogue)?;
    }
    if let Some(dialogue) = &set.progress {
        write_dialogue(writer, dialogue)?;
    }
    if let Some(dialogue) = &set.turnin {
        write_dialogue(writer, dialogue)?;
    }
    if let Some(dialogue) = &set.done {
        write_dialogue(writer, dialogue)?;
    }
    Ok(())
}

fn write_dialogue(writer: &mut Writer, dialogue: &Dialogue) -> Result<(), ProtocolError> {
    match &dialogue.text {
        Some(text) => {
            writer.write_u8(1);
            writer.write_string(text)?;
        }
        None => writer.write_u8(0),
    }
    Ok(())
}

fn write_state(writer: &mut Writer, state: &QuestState) -> Result<(), ProtocolError> {
    writer.write_string(&state.state)?;
    writer.write_u8(u8::from(state.ready));
    writer.write_i64(state.completed_at);
    writer.write_u16_list_len(state.objectives.len())?;
    for (id, objective) in &state.objectives {
        writer.write_string(id)?;
        writer.write_i32(objective.count);
        writer.write_i32(objective.progress);
        writer.write_u8(u8::from(objective.complete));
    }
    Ok(())
}
