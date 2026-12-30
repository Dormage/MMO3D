//! What a bot wears, and what it buys next. Everything comes from the auction
//! house, where crafters and players sell it.

use std::collections::BTreeMap;

use crate::crafter;
use crate::trade::{Source, Trade};
use crate::wire::{Bag, Order};

const WEAPONS: [&str; 11] = [
    "waraxe",
    "katana",
    "scimitar",
    "mace",
    "flail",
    "long_spear",
    "trident",
    "longsword",
    "scythe",
    "loop_staff",
    "arming_sword",
];
const SHIELDS: [&str; 4] = ["round_shield", "aspis", "kite_shield", "tower_shield"];
/// Chest, legs, helmet and boots of one style.
const SUITS: [[&str; 4]; 4] = [
    [
        "plate_chestplate",
        "plate_leggings",
        "plate_helmet",
        "plate_boots",
    ],
    ["mail_hauberk", "mail_leggings", "mail_coif", "mail_boots"],
    [
        "leather_tunic",
        "leather_pants",
        "leather_helmet",
        "leather_boots",
    ],
    ["cloth_robe", "cloth_pants", "cloth_hood", "cloth_shoes"],
];
const SUIT_SLOTS: [&str; 4] = ["chest", "legs", "helmet", "boots"];

/// The most it pays for a plain piece, compared to what the materials usually
/// cost.
const DEAR: f64 = 2.0;
/// Share of its gold a rich bot is ready to spend on one better piece.
const TREAT: f64 = 0.1;
/// What a piece of its favourite style may cost more than another one.
const STYLE: f64 = 1.3;
/// Better pieces are for selling, not for wearing.
const PLAIN: i32 = 2;

/// A place on the body and what may go there, its favourite first.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Wish {
    pub slot: &'static str,
    pub keys: Vec<&'static str>,
}

impl Wish {
    fn new(slot: &'static str, all: &[&'static str], favourite: usize) -> Self {
        let mut keys = all.to_vec();
        keys.rotate_left(favourite);
        Self { slot, keys }
    }

    /// What a plain one costs, more or less.
    pub fn price(&self) -> i64 {
        (crafter::usual_cost(self.keys[0], 1) * STYLE) as i64
    }

    fn worn(&self, bag: &Bag) -> bool {
        bag.slots
            .get(self.slot)
            .is_some_and(|item| self.keys.contains(&item.key.as_str()))
    }

    /// The best piece on offer for at most `gold`, and the cheapest of those.
    fn choose<'a>(&self, gold: i64, book: &'a BTreeMap<i64, Order>) -> Option<&'a Order> {
        let limit = |key: &str| {
            let plain = crafter::usual_cost(key, 1) * DEAR;
            (plain.max(gold as f64 * TREAT) as i64).min(gold)
        };
        book.values()
            .filter(|order| order.sell && !order.mine)
            .filter(|order| self.keys.contains(&order.key.as_str()))
            .filter(|order| order.price <= limit(&order.key))
            .min_by_key(|order| {
                let favourite = order.key == self.keys[0];
                let price = order.price as f64 * if favourite { 1.0 } else { STYLE };
                (-order.tier, price as i64, order.id)
            })
    }
}

/// Something on the auction house that a bot wants to have.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Purchase {
    pub key: String,
    pub tier: i32,
    pub price: i64,
}

impl From<&Order> for Purchase {
    fn from(order: &Order) -> Self {
        Self {
            key: order.key.clone(),
            tier: order.tier,
            price: order.price,
        }
    }
}

/// How a bot gets something it cannot work without.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Need {
    Buy(Purchase),
    /// Nobody sells one. An open order tells the crafters.
    Order(Purchase),
    /// It has to wait, or earn some gold first.
    Wait,
}

/// The outfit one bot saves up for.
#[derive(Debug, Clone)]
pub struct Outfit {
    /// It cannot work without this.
    main: Option<Wish>,
    /// The rest, most important first.
    rest: Vec<Wish>,
}

impl Outfit {
    /// `taste` picks the style, so a bot keeps it for life.
    pub fn new(trade: &Trade, taste: u64) -> Self {
        let pick = |shift: u32, count: usize| (taste >> shift) as usize % count;
        let suit = |piece: usize| {
            let all = SUITS.map(|suit| suit[piece]);
            Wish::new(SUIT_SLOTS[piece], &all, pick(0, SUITS.len()))
        };
        let shield = || Wish::new("off_hand", &SHIELDS, pick(8, SHIELDS.len()));
        let (main, rest) = match trade.source {
            // Tools take both hands, so no shield.
            Source::Nodes(_) => (
                trade.tool.map(|tool| Wish::new("main_hand", &[tool], 0)),
                vec![suit(0), suit(1), suit(3), suit(2)],
            ),
            Source::Monsters => (
                Some(Wish::new("main_hand", &WEAPONS, pick(16, WEAPONS.len()))),
                vec![suit(0), shield(), suit(1), suit(2), suit(3)],
            ),
            // It runs, it does not fight.
            Source::Market => (None, vec![suit(0), suit(1), suit(3), suit(2)]),
            // It never leaves town.
            Source::Bench => (None, Vec::new()),
        };
        Self { main, rest }
    }

    fn wishes(&self) -> impl Iterator<Item = &Wish> {
        self.main.iter().chain(&self.rest)
    }

    /// Something in the bag that should be worn: its slot in the bag and on
    /// the body.
    pub fn to_wear(&self, bag: &Bag) -> Option<(String, &'static str)> {
        self.wishes().find_map(|wish| {
            let main = Some(wish) == self.main.as_ref();
            // A tool replaces a sword, but armour stays on.
            let taken = if main {
                wish.worn(bag)
            } else {
                bag.slots.contains_key(wish.slot)
            };
            let fits = |item: &crate::wire::Item| {
                wish.keys.contains(&item.key.as_str())
                    && (main || item.tier <= PLAIN || self.main.is_some())
            };
            let (slot, _) = bag.carried().find(|(_, item)| !taken && fits(item))?;
            Some((slot.clone(), wish.slot))
        })
    }

    /// Whether it has what it takes to work.
    pub fn ready(&self, bag: &Bag) -> bool {
        self.main.as_ref().is_none_or(|wish| wish.worn(bag))
    }

    /// How to get the one thing it cannot work without. Its own open orders
    /// hold some of its gold.
    pub fn need(&self, bag: &Bag, book: &BTreeMap<i64, Order>) -> Option<Need> {
        let main = self.main.as_ref().filter(|wish| !wish.worn(bag))?;
        let ordered: i64 = own_bids(book).map(|order| order.price).sum();
        let gold = bag.gold + ordered;
        if let Some(offer) = main.choose(gold, book) {
            return Some(Need::Buy(offer.into()));
        }
        let price = main.price();
        Some(if ordered == 0 && gold >= price {
            Need::Order(Purchase {
                key: main.keys[0].to_string(),
                tier: 1,
                price,
            })
        } else {
            Need::Wait
        })
    }

    /// Whether going out like this is asking for trouble.
    pub fn exposed(&self, bag: &Bag) -> bool {
        !self.ready(bag) || (!self.rest.is_empty() && !bag.slots.contains_key("chest"))
    }

    /// Price of the whole outfit.
    pub fn cost(&self) -> i64 {
        self.wishes().map(Wish::price).sum()
    }

    /// Gold to keep after filling `wish`: enough to buy everything again after
    /// a death. The first armour only has to leave the price of a tool.
    fn savings(&self, bag: &Bag, wish: &Wish) -> i64 {
        let main = self.main.as_ref().map_or(0, Wish::price);
        if self.rest.first() == Some(wish) {
            return main;
        }
        let owned = |it: &&Wish| *it == wish || bag.slots.contains_key(it.slot);
        main + self.rest.iter().filter(owned).map(Wish::price).sum::<i64>()
    }

    /// The next improvement on offer that still leaves enough to replace it all.
    pub fn upgrade(&self, bag: &Bag, book: &BTreeMap<i64, Order>) -> Option<Purchase> {
        self.rest
            .iter()
            .filter(|wish| !bag.slots.contains_key(wish.slot))
            .find_map(|wish| wish.choose(bag.gold - self.savings(bag, wish), book))
            .map(Purchase::from)
    }
}

/// Gear it ordered and nobody has sold it yet.
pub fn own_bids(book: &BTreeMap<i64, Order>) -> impl Iterator<Item = &Order> {
    book.values()
        .filter(|order| order.mine && !order.sell && crafter::is_gear(&order.key))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::trade;
    use crate::wire::Item;

    fn put(bag: &mut Bag, slot: &str, key: &str) {
        let item = Item {
            uid: 1,
            key: key.to_string(),
            tier: 1,
            count: 1,
        };
        bag.slots.insert(slot.to_string(), item);
    }

    fn book(rows: &[(&str, i32, i64)]) -> BTreeMap<i64, Order> {
        rows.iter()
            .zip(1..)
            .map(|((key, tier, price), id)| {
                let order = Order {
                    id,
                    key: (*key).to_string(),
                    tier: *tier,
                    count: 1,
                    price: *price,
                    sell: true,
                    mine: false,
                };
                (id, order)
            })
            .collect()
    }

    /// Everything at tier 1, for a fifth more than the materials.
    fn full() -> BTreeMap<i64, Order> {
        let rows: Vec<(&str, i32, i64)> = SUITS
            .iter()
            .flatten()
            .chain(&WEAPONS)
            .chain(&SHIELDS)
            .chain(&["pickaxe", "woodcutting_axe"])
            .map(|key| (*key, 1, (crafter::usual_cost(key, 1) * 1.2) as i64))
            .collect();
        book(&rows)
    }

    /// Buy and wear until nothing changes, as the bot does.
    fn dress(outfit: &Outfit, bag: &mut Bag, book: &BTreeMap<i64, Order>) {
        for _ in 0..40 {
            if let Some((from, to)) = outfit.to_wear(bag) {
                let item = bag.slots.remove(&from).unwrap();
                bag.slots.insert(to.to_string(), item);
                continue;
            }
            let piece = match outfit.need(bag, book) {
                Some(Need::Buy(piece)) => piece,
                Some(_) => return,
                None => match outfit.upgrade(bag, book) {
                    Some(piece) => piece,
                    None => return,
                },
            };
            bag.gold -= piece.price;
            put(bag, "0", &piece.key);
        }
        panic!("never satisfied");
    }

    #[test]
    fn dresses_from_the_auction_house_and_keeps_savings() {
        for kind in ["wood", "ore", "essence", "trade"] {
            for taste in [0, 0x1_0203, 0xF_0F0F, u64::MAX] {
                let outfit = Outfit::new(trade::find(kind).unwrap(), taste);
                let mut bag = Bag {
                    gold: 500,
                    ..Bag::default()
                };
                dress(&outfit, &mut bag, &full());
                assert!(bag.gold >= 0);
                assert!(outfit.ready(&bag) && !outfit.exposed(&bag), "{kind}");
                bag.gold = 2000;
                dress(&outfit, &mut bag, &full());
                let hands = match kind {
                    "essence" => 2,
                    "trade" => 0,
                    _ => 1,
                };
                assert_eq!(bag.slots.len(), 4 + hands);
                // Killed and robbed of everything, it can dress again.
                assert!(bag.gold >= outfit.cost());
            }
        }
    }

    #[test]
    fn a_crafter_needs_nothing_to_work() {
        let outfit = Outfit::new(trade::find("craft").unwrap(), 5);
        let bag = Bag::default();
        assert!(outfit.ready(&bag) && !outfit.exposed(&bag));
        assert_eq!(outfit.need(&bag, &full()), None);
        assert_eq!(outfit.upgrade(&bag, &full()), None);
    }

    #[test]
    fn a_robbed_bot_orders_a_tool_nobody_sells() {
        let miner = Outfit::new(trade::find("ore").unwrap(), 0);
        let mut bag = Bag {
            gold: 20,
            ..Bag::default()
        };
        // A sword does not mine.
        put(&mut bag, "main_hand", "arming_sword");
        assert!(!miner.ready(&bag));
        assert_eq!(miner.need(&bag, &BTreeMap::new()), Some(Need::Wait));
        bag.gold = 200;
        let Some(Need::Order(piece)) = miner.need(&bag, &BTreeMap::new()) else {
            panic!("does not ask for a tool");
        };
        assert_eq!((piece.key.as_str(), piece.tier), ("pickaxe", 1));
        // It waits for its order, and takes an offer as soon as there is one.
        let mut offers = book(&[("pickaxe", 1, piece.price)]);
        let order = offers.get_mut(&1).unwrap();
        (order.sell, order.mine) = (false, true);
        bag.gold -= piece.price;
        assert_eq!(miner.need(&bag, &offers), Some(Need::Wait));
        offers.extend(book(&[("mace", 1, 5), ("mace", 1, 5), ("pickaxe", 1, 120)]).split_off(&2));
        let Some(Need::Buy(piece)) = miner.need(&bag, &offers) else {
            panic!("does not buy the tool");
        };
        assert_eq!(piece.price, 120);
    }

    #[test]
    fn the_rich_wear_better_gear_but_nobody_overpays() {
        let wish = Wish::new("chest", &SUITS.map(|suit| suit[0]), 0);
        let offers = book(&[
            ("plate_chestplate", 1, 110),
            ("cloth_robe", 1, 100),
            ("leather_tunic", 2, 300),
            ("mail_hauberk", 1, 400),
        ]);
        let price = |gold| wish.choose(gold, &offers).map(|order| order.price);
        assert_eq!(price(50), None);
        // Its favourite may cost a little more.
        assert_eq!(price(120), Some(110));
        assert_eq!(price(5000), Some(300));
        assert_eq!(wish.choose(5000, &book(&[("cloth_robe", 1, 900)])), None);
    }
}
