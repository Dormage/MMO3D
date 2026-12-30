//! The jobs a bot can have, and what each one turns into money.

use std::collections::BTreeMap;
use std::sync::LazyLock;

use serde::Deserialize;

/// What only monsters and chests drop. Almost all gear needs one of its tier.
static SPECIAL: LazyLock<BTreeMap<String, Vec<String>>> = LazyLock::new(|| {
    #[derive(Deserialize)]
    struct File {
        #[serde(rename = "SPECIAL")]
        special: BTreeMap<String, Vec<String>>,
    }
    let file: File = serde_json::from_str(include_str!("../../backend_v2/data/inventory.json"))
        .expect("the item list is readable");
    file.special
});

pub fn is_special(key: &str) -> bool {
    SPECIAL.contains_key(key)
}

/// Bag request numbers of the refineries, as in `scripts/wire.gd`.
const MILL_WOOD: u8 = 4;
const SMELT_ORE: u8 = 5;
const REFINE_ESSENCE: u8 = 6;

#[derive(PartialEq, Eq, Clone, Copy, Debug)]
pub enum Source {
    /// Resource nodes of this kind.
    Nodes(&'static str),
    Monsters,
    /// The crafting bench, with materials from the auction house.
    Bench,
    /// Cheap gear on the auction house, for the Black Market.
    Market,
}

pub struct Trade {
    /// Name used by the dashboard.
    pub kind: &'static str,
    /// How it introduces itself.
    pub job: &'static str,
    pub craft: &'static str,
    pub source: Source,
    pub tool: Option<&'static str>,
    /// What it brings home.
    pub raw: &'static str,
    /// How to call several of them.
    pub plural: &'static str,
    /// Refined materials, worst first.
    pub goods: &'static [&'static str],
    /// Service ids of its refineries in town.
    pub stations: &'static [i32],
    pub refine: u8,
    /// Size of a trip compared to a woodcutter's.
    pub share: f64,
}

pub static TRADES: [Trade; 5] = [
    Trade {
        kind: "wood",
        job: "a woodcutter",
        craft: "I fell trees and sell the wood",
        source: Source::Nodes("wood"),
        tool: Some("woodcutting_axe"),
        raw: "wood_log",
        plural: "logs",
        goods: &[
            "scavenged_wood",
            "seasoned_wood",
            "treated_wood",
            "densified_wood",
            "tempered_wood",
            "primordial_wood",
        ],
        stations: &[109, 110, 111],
        refine: MILL_WOOD,
        share: 1.0,
    },
    Trade {
        kind: "ore",
        job: "a miner",
        craft: "I dig ore and sell the metal",
        source: Source::Nodes("ore"),
        tool: Some("pickaxe"),
        raw: "ore",
        plural: "ore",
        goods: &[
            "slag_metal",
            "smelted_metal",
            "purified_metal",
            "annealed_metal",
            "tempered_metal",
            "primordial_metal",
        ],
        stations: &[112, 113, 114],
        refine: SMELT_ORE,
        share: 1.0,
    },
    Trade {
        kind: "essence",
        job: "an essence hunter",
        craft: "I hunt monsters for their essence",
        source: Source::Monsters,
        tool: None,
        raw: "knowledge_essence",
        plural: "essences",
        goods: &[
            "knowledge_dust",
            "knowledge_fragment",
            "knowledge_shard",
            "knowledge_core",
            "ancient_knowledge",
            "primordial_knowledge",
        ],
        stations: &[115, 116, 117],
        refine: REFINE_ESSENCE,
        // Monsters drop one each.
        share: 0.5,
    },
    Trade {
        kind: "craft",
        job: "a crafter",
        craft: "I make rings, amulets and other gear",
        source: Source::Bench,
        tool: None,
        raw: "",
        plural: "",
        goods: &[],
        stations: &[],
        refine: 0,
        share: 1.0,
    },
    Trade {
        kind: "trade",
        job: "a trader",
        craft: "I buy gear here and carry it to the Black Market",
        source: Source::Market,
        tool: None,
        raw: "",
        plural: "",
        goods: &[],
        stations: &[],
        refine: 0,
        share: 1.0,
    },
];

pub fn find(kind: &str) -> Option<&'static Trade> {
    TRADES.iter().find(|trade| trade.kind == kind)
}
