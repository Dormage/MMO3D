use anyhow::Result;
use serde_json::json;

use crate::events::Event;
use crate::events::admin::{AdminFailure, AdminReply};
use crate::game::models::inventory::market_type;
use crate::sim::state::Sim;
use crate::storage::market::Pricing;

pub(super) fn handle(sim: &mut Sim, pricing: Pricing, reply: AdminReply) -> Result<Vec<Event>> {
    let items = sim.catalogs.items.clone();
    let outcome = sim.market.configure(&pricing, |key, tier| {
        market_type(&items, key, tier as i32).unwrap_or_else(|_| {
            crate::storage::market::MarketType {
                key: key.to_string(),
                tier,
                group: String::new(),
            }
        })
    });
    let result = match outcome {
        Ok(()) => Ok(json!({"message": "Pricing saved. New offers are live."})),
        Err(error) => Err(AdminFailure::invalid(error.to_string())),
    };
    let _ = reply.send(result);
    Ok(Vec::new())
}
