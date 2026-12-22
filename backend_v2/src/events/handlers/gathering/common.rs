use crate::game::combat::core::geometry::distance;
use crate::game::models::inventory::BagItem;
use crate::game::services::gathering::{Node, REACH};
use crate::sim::state::Sim;

/// The main hand tool, if the hero has one equipped.
pub(super) fn main_hand(sim: &Sim, actor: i64) -> Option<BagItem> {
    sim.inventories
        .get(&actor)?
        .bag
        .equipment()
        .get("main_hand")
        .cloned()
}

pub(super) fn matches(tool: &BagItem, node: &Node) -> bool {
    let wanted = if node.kind == "ore" {
        "pickaxe"
    } else {
        "woodcutting_axe"
    };
    tool.key == wanted
}

/// Java `Gathering.close`: within reach and a clear line to the site.
pub(super) fn close(sim: &Sim, actor: i64, region: &str, node: &Node) -> bool {
    let Some(snapshot) = sim.world.snapshot(actor) else {
        return false;
    };
    let Some(point) = node.point() else {
        return false;
    };
    let Some(anchor) = sim.world.anchor(actor) else {
        return false;
    };
    distance(snapshot.position, point) <= REACH && sim.world.clear(region, anchor, point)
}
