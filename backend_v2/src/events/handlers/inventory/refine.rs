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
    let Some(mut prepared) = common::prepare(sim, request, "refine")? else {
        return Ok(Vec::new());
    };
    let near_station = sim.world.near_service(request.id, station);
    let at_market = common::at_market(sim, request.id);
    let product = sim
        .catalogs
        .items
        .offers(OfferGroup::Refine)
        .get(&offer)
        .map(|offer| (offer.key.clone(), offer.tier));
    let result = (|| {
        let product = product.ok_or_else(|| "Unknown offer.".to_string())?;
        let command = Command {
            action: Some("refine".to_string()),
            station,
            offer: Some(offer),
            dest,
            ..Command::default()
        };
        let outcome =
            prepared
                .bag
                .trade(&command, near_station, at_market, "", &sim.catalogs.items)?;
        Ok(OpOutcome::committed()
            .sale(outcome.sale)
            .audit_opt(outcome.audit_reason)
            .event(InventoryEvent::Crafted {
                id: request.id,
                key: product.0,
                tier: product.1,
            }))
    })();
    common::finish(sim, prepared, result)
}
