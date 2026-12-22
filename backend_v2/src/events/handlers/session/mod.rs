//! Routes each session event to one handler file.

use anyhow::Result;

use crate::events::{Event, SessionEvent};
use crate::sim::state::Sim;

mod arena;
mod auction_history;
mod chat;
pub(crate) mod common;
mod create_character;
mod enter_world;
mod entered;
mod gather_request;
mod invalid_packet;
mod inventory_request;
mod login;
mod login_checked;
mod move_request;
mod quest_request;
mod register;
mod register_hashed;
mod resume;
mod sign_out;
mod social_request;
mod stop;
mod terrain_click;
mod tick;
mod ticket;
mod travel;
mod unhandled_packet;
mod zone_ready;

pub fn handle(sim: &mut Sim, event: SessionEvent) -> Result<Vec<Event>> {
    match event {
        SessionEvent::LoginRequested {
            conn,
            sequence,
            username,
            password,
        } => login::handle(sim, conn, sequence, username, password),
        SessionEvent::RegisterRequested {
            conn,
            sequence,
            username,
            password,
            creator,
        } => register::handle(sim, conn, sequence, username, password, creator),
        SessionEvent::RegisterHashed {
            conn,
            sequence,
            username,
            password_hash,
            creator,
        } => register_hashed::handle(sim, conn, sequence, username, password_hash, creator),
        SessionEvent::LoginChecked {
            conn,
            sequence,
            username,
            account_id,
            register,
        } => login_checked::handle(sim, conn, sequence, username, account_id, register),
        SessionEvent::CreateCharacterRequested {
            conn,
            sequence,
            name,
            region,
            look,
            trailing,
        } => create_character::handle(sim, conn, sequence, name, region, look, trailing),
        SessionEvent::EnterWorldRequested {
            conn,
            sequence,
            character_id,
        } => enter_world::handle(sim, conn, sequence, character_id),
        SessionEvent::SessionTicketRequested { conn, sequence } => {
            ticket::handle(sim, conn, sequence)
        }
        SessionEvent::ResumeRequested {
            conn,
            sequence,
            ticket,
        } => resume::handle(sim, conn, sequence, ticket),
        SessionEvent::SignOutRequested { conn } => sign_out::handle(sim, conn),
        SessionEvent::ZoneReady {
            conn,
            sequence,
            region,
        } => zone_ready::handle(sim, conn, sequence, region),
        SessionEvent::ChatRequested {
            conn,
            sequence,
            payload,
        } => chat::handle(sim, conn, sequence, &payload),
        SessionEvent::OpenNpcRequested {
            conn,
            sequence,
            payload,
        } => quest_request::handle(sim, conn, sequence, quest_request::Kind::Open, &payload),
        SessionEvent::QuestAcceptRequested {
            conn,
            sequence,
            payload,
        } => quest_request::handle(sim, conn, sequence, quest_request::Kind::Accept, &payload),
        SessionEvent::QuestCompleteRequested {
            conn,
            sequence,
            payload,
        } => quest_request::handle(sim, conn, sequence, quest_request::Kind::Complete, &payload),
        SessionEvent::SocialRequested {
            conn,
            sequence,
            payload,
        } => social_request::handle(sim, conn, sequence, &payload),
        SessionEvent::GatherResourceRequested {
            conn,
            sequence,
            resource,
        } => gather_request::handle(sim, conn, sequence, resource),
        SessionEvent::InventoryRequested {
            conn,
            sequence,
            payload,
        } => inventory_request::handle(sim, conn, sequence, &payload),
        SessionEvent::AuctionHistoryRequested {
            conn,
            sequence,
            payload,
        } => auction_history::handle(sim, conn, sequence, &payload),
        SessionEvent::ArenaRequested {
            conn,
            sequence,
            payload,
        } => arena::handle(sim, conn, sequence, &payload),
        SessionEvent::TerrainClickRequested {
            conn,
            sequence,
            point,
        } => terrain_click::handle(sim, conn, sequence, point),
        SessionEvent::MoveRequested {
            conn,
            sequence,
            destination,
        } => move_request::handle(sim, conn, sequence, destination),
        SessionEvent::StopRequested { conn, sequence } => stop::handle(sim, conn, sequence),
        SessionEvent::TeleportRequested {
            conn,
            sequence,
            origin,
            destination,
        } => travel::handle(sim, conn, sequence, origin, destination),
        SessionEvent::Tick { tick, moving } => tick::handle(sim, tick, moving),
        SessionEvent::Entered { conn, id, region } => entered::handle(sim, conn, id, region),
        SessionEvent::InvalidPacket {
            conn,
            sequence,
            message_type,
        } => invalid_packet::handle(sim, conn, sequence, message_type),
        SessionEvent::UnhandledPacket {
            conn,
            sequence,
            message_type,
            payload,
        } => unhandled_packet::handle(sim, conn, sequence, message_type, payload),
    }
}
