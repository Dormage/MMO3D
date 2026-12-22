use anyhow::Result;

use crate::events::handlers::inventory::common as inventory_common;
use crate::events::handlers::inventory::market;
use crate::events::handlers::session::common as session_common;
use crate::events::session::ClientReply;
use crate::events::{Event, InventoryEvent, InventoryRequest};
use crate::game::services::inventory;
use crate::ids::ConnId;
use crate::sim::state::Sim;

use super::common;

const INVALID: &str = "Invalid request.";
const CHANGED: &str = "Bag changed. Try again.";

pub(super) fn handle(
    sim: &mut Sim,
    conn: ConnId,
    sequence: u16,
    payload: &[u8],
) -> Result<Vec<Event>> {
    let Some(id) = common::in_world(sim, conn) else {
        return Ok(Vec::new());
    };
    let reply = ClientReply { conn, sequence };
    if let Some(session) = sim.sessions.get_mut(&conn) {
        session.ack = sequence;
    }
    if common::defeated(sim, id) {
        inventory_common::respond_inventory(sim, id, reply, "Defeated");
        return Ok(Vec::new());
    }
    if inventory::load(sim, id).is_err() {
        return Ok(Vec::new());
    }
    if payload.is_empty() {
        inventory_common::respond_inventory(sim, id, reply, "");
        market::sync_market(sim, id, conn, sequence);
        let requester = sim.sessions.get(&conn).cloned();
        let region = requester
            .as_ref()
            .map(|session| session.region.clone())
            .unwrap_or_default();
        let viewers: Vec<_> = sim
            .sessions
            .values()
            .filter(|session| session.region == region)
            .cloned()
            .collect();
        if requester.is_some_and(|session| session.expires == 0) {
            for viewer in viewers {
                session_common::appearance(sim, conn, sequence, &viewer);
            }
        }
        return Ok(Vec::new());
    }
    let text = String::from_utf8_lossy(payload);
    if text.encode_utf16().count() > 2048 {
        inventory_common::respond_inventory(sim, id, reply, INVALID);
        return Ok(Vec::new());
    }
    let value: serde_json::Value = match serde_json::from_str(&text) {
        Ok(value) => value,
        Err(_) => {
            inventory_common::respond_inventory(sim, id, reply, INVALID);
            return Ok(Vec::new());
        }
    };
    if !value.is_object() {
        inventory_common::respond_inventory(sim, id, reply, INVALID);
        return Ok(Vec::new());
    }
    let command = match crate::game::models::inventory::parse_command(&value) {
        Some(command) => command,
        None => {
            inventory_common::respond_inventory(sim, id, reply, INVALID);
            return Ok(Vec::new());
        }
    };
    if command.action.is_none() {
        inventory_common::respond_inventory(sim, id, reply, INVALID);
        return Ok(Vec::new());
    }
    let current_revision = sim
        .inventories
        .get(&id)
        .map(|inventory| inventory.revision());
    if command.rev.is_none() || command.rev != current_revision {
        inventory_common::respond_inventory(sim, id, reply, CHANGED);
        return Ok(Vec::new());
    }
    let action = command.action.clone().unwrap_or_default();
    let combat = sim.combat.actor(id).map_or_else(
        || {
            sim.heroes
                .get(&id)
                .map(|hero| hero.combat(sim.tick as i64))
                .unwrap_or(0)
        },
        |actor| {
            if sim.tick >= actor.engaged_until {
                0
            } else if actor.aggressive {
                2
            } else {
                1
            }
        },
    );
    let request = InventoryRequest {
        id,
        reply: Some(reply),
        combat,
        rev: command.rev,
    };
    let event = match action.as_str() {
        "pickup" => InventoryEvent::Pickup {
            request,
            drop_id: command.drop_id,
        },
        "pickup_nearby" => InventoryEvent::PickupNearby { request },
        "bank_item" => InventoryEvent::BankItem {
            request,
            bank: command.bank.unwrap_or_default(),
            src: command.src,
            dest: command.dest,
            uid: command.uid,
            from: command.from,
            to: command.to,
        },
        "bank_gold" => InventoryEvent::BankGold {
            request,
            bank: command.bank.unwrap_or_default(),
            deposit: command.deposit,
            amount: command.amount,
        },
        "mill_wood" | "smelt_ore" | "refine_essence" => {
            let event = match action.as_str() {
                "mill_wood" => InventoryEvent::MillWood {
                    request,
                    station: command.station,
                },
                "smelt_ore" => InventoryEvent::SmeltOre {
                    request,
                    station: command.station,
                },
                _ => InventoryEvent::RefineEssence {
                    request,
                    station: command.station,
                },
            };
            return apply_inventory(sim, event);
        }
        "buy" => InventoryEvent::Buy {
            request,
            station: command.station,
            shop: command.shop,
            offer: command.offer.unwrap_or_default(),
            dest: command.dest,
        },
        "sell" => InventoryEvent::Sell {
            request,
            station: command.station,
            shop: command.shop,
            src: command.src,
            uid: command.uid,
            price: command.price,
        },
        "craft" => InventoryEvent::Craft {
            request,
            station: command.station,
            offer: command.offer.unwrap_or_default(),
            dest: command.dest,
        },
        "refine" => InventoryEvent::Refine {
            request,
            station: command.station,
            offer: command.offer.unwrap_or_default(),
            dest: command.dest,
        },
        "drop" => InventoryEvent::Drop {
            request,
            src: command.src,
            uid: command.uid,
        },
        "split" => InventoryEvent::Split {
            request,
            src: command.src,
            uid: command.uid,
            amount: command.amount,
        },
        "move" => InventoryEvent::Move {
            request,
            src: command.src,
            dest: command.dest,
            uid: command.uid,
        },
        "equip" => InventoryEvent::Equip {
            request,
            src: command.src,
            dest: command.dest,
            uid: command.uid,
        },
        "unequip" => InventoryEvent::Unequip {
            request,
            src: command.src,
            dest: command.dest,
            uid: command.uid,
        },
        "market_quotes" => InventoryEvent::MarketQuotes { request },
        "auction_edit" => InventoryEvent::AuctionEdit {
            request,
            id: i64::from(command.id),
            price: command.price,
            count: command.count,
        },
        "auction_create" => InventoryEvent::AuctionCreate {
            request,
            src: command.src,
            uid: command.uid,
            key: command.key,
            tier: command.tier,
            sell: command.sell,
            count: command.count,
            price: command.price,
        },
        "auction_cancel" => InventoryEvent::AuctionCancel {
            request,
            id: i64::from(command.id),
        },
        "auction_fill" => InventoryEvent::AuctionFill {
            request,
            id: i64::from(command.id),
            count: command.count,
        },
        _ if action.starts_with("auction_") => InventoryEvent::AuctionInvalid { request },
        _ => InventoryEvent::UnknownAction {
            request,
            action: action.clone(),
        },
    };
    apply_inventory(sim, event)
}

/// Java packet commands commit the bag and apply the immediate gear effects
/// before the next queued packet runs. Follow-up events that Java enqueues,
/// such as crafted quest progress, stay on the main queue.
fn apply_inventory(sim: &mut Sim, event: InventoryEvent) -> Result<Vec<Event>> {
    use std::collections::VecDeque;

    use crate::events::handlers::dispatch;
    use crate::events::{CombatEvent, MovementEvent, QuestEvent};

    let mut pending = VecDeque::from([Event::Inventory(event)]);
    let mut queued = Vec::new();
    while let Some(event) = pending.pop_front() {
        let children = match dispatch(sim, event) {
            Ok(children) => children,
            Err(error) => {
                eprintln!("[inventory] request follow-up failed: {error:#}");
                continue;
            }
        };
        let mut immediate = Vec::new();
        for child in children {
            let now = matches!(
                &child,
                Event::Inventory(
                    InventoryEvent::Changed { .. } | InventoryEvent::EquipmentChanged { .. }
                ) | Event::Quest(QuestEvent::TouchInventory { .. })
                    | Event::Combat(
                        CombatEvent::CancelRequested { .. } | CombatEvent::EquipmentChanged { .. }
                    )
                    | Event::Movement(MovementEvent::SpeedChanged { .. })
            );
            if now {
                immediate.push(child);
            } else {
                queued.push(child);
            }
        }
        for child in immediate.into_iter().rev() {
            pending.push_front(child);
        }
    }
    Ok(queued)
}
