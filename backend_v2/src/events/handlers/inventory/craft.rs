use anyhow::Result;

use crate::content::items::OfferGroup;
use crate::events::handlers::inventory::common::{self, OpOutcome};
use crate::events::{Event, InventoryEvent, InventoryRequest};
use crate::game::models::inventory::Command;
use crate::sim::state::Sim;

pub(super) fn handle(
    sim: &mut Sim,
    request: InventoryRequest,
    station: i32,
    offer: String,
    dest: String,
) -> Result<Vec<Event>> {
    let Some(mut prepared) = common::prepare(sim, request, "craft")? else {
        return Ok(Vec::new());
    };
    let near_station = sim.world.near_service(request.id, station);
    let at_market = common::at_market(sim, request.id);
    let store = sim.store.clone();
    let result = (|| {
        let command = Command {
            action: Some("craft".to_string()),
            station,
            offer: Some(offer.clone()),
            dest,
            ..Command::default()
        };
        let outcome = prepared.bag.trade(
            &command,
            near_station,
            at_market,
            || {
                store.username(request.id).map_err(|error| {
                    eprintln!(
                        "[inventory] username for character {}: {error:#}",
                        request.id
                    );
                    "Inventory save failed.".to_string()
                })
            },
            &sim.catalogs.items,
        )?;
        let mut outcome = OpOutcome::committed()
            .sale(outcome.sale)
            .audit_opt(outcome.audit_reason);
        if let Some(product) = sim.catalogs.items.offers(OfferGroup::Recipes).get(&offer) {
            outcome = outcome.event(InventoryEvent::Crafted {
                id: request.id,
                key: product.key.clone(),
                tier: product.tier,
            });
        }
        Ok(outcome)
    })();
    common::finish(sim, prepared, result)
}
