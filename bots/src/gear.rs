//! What a bot wears, and what it buys next. Everything but the plain tools comes
//! from the auction house, where crafters and players sell it.

use std::collections::BTreeMap;

use crate::crafter;
use crate::trade::{Source, Trade};
use crate::wire::{Bag, Item, Order};

const WEAPONS: [&str; 15] = [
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
    "s_staff",
    "curse_staff",
    "recurve_bow",
    "great_bow",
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

/// What the blacksmith asks for a pickaxe or a woodcutting axe.
pub const TOOL_PRICE: i64 = 100;
/// The most it pays for a plain piece, compared to what the materials usually
/// cost.
const DEAR: f64 = 2.0;
/// Share of its gold a rich bot is ready to spend on one better piece.
const TREAT: f64 = 0.4;
/// What a piece of its favourite style may cost more than another one.
const STYLE: f64 = 1.3;
/// Better pieces are for selling when a trader carries them.
const PLAIN: i32 = 2;
/// Open orders for gear at the same time.
const BIDS: usize = 3;
/// How much more it offers each time nobody delivers.
const RAISE: f64 = 1.5;
/// The most it ever offers, compared to what the materials usually cost.
const DEAREST: f64 = 12.0;
/// Hunters order this tier even when they wear nothing: monsters drop more
/// ingredients for it than for plain pieces.
const SOUGHT: i32 = 2;

/// The chance that a monster the bot can beat drops this ingredient of this
/// tier.
pub type Chance<'a> = &'a dyn Fn(&str, i32) -> f64;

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
        self.tier(bag) > 0
    }

    /// Tier of what it wears there, 0 for nothing useful.
    fn tier(&self, bag: &Bag) -> i32 {
        bag.slots
            .get(self.slot)
            .filter(|item| self.keys.contains(&item.key.as_str()))
            .map_or(0, |item| item.tier)
    }

    /// The piece above tier `worn` that has the best chance to get made, with its
    /// tier: the ingredient is on sale, or the hunters can find it. Its favourite
    /// among equals.
    fn likely(
        &self,
        worn: i32,
        book: &BTreeMap<i64, Order>,
        chance: Chance,
    ) -> (&'static str, i32) {
        let mut best = (self.keys[0], worn + 1);
        let mut odds = 0.0;
        for tier in worn + 1..=SOUGHT.max(worn + 1).min(6) {
            for key in &self.keys {
                let found = if crafter::within_reach(key, tier, book) {
                    1.0
                } else {
                    crafter::ingredient(key, tier).map_or(0.0, |part| chance(part, tier))
                };
                if found > odds {
                    (best, odds) = ((*key, tier), found);
                }
            }
        }
        best
    }

    /// The best piece on offer above tier `worn` for at most `gold`, and the
    /// cheapest of those.
    fn choose<'a>(
        &self,
        worn: i32,
        gold: i64,
        book: &'a BTreeMap<i64, Order>,
    ) -> Option<&'a Order> {
        let limit = |order: &Order| {
            let fair = crafter::usual_cost(&order.key, order.tier) * DEAR;
            let plain = crafter::usual_cost(&order.key, 1) * DEAR;
            (plain.max(gold as f64 * TREAT).min(fair) as i64).min(gold)
        };
        book.values()
            .filter(|order| order.sell && !order.mine)
            .filter(|order| self.keys.contains(&order.key.as_str()))
            .filter(|order| order.tier > worn && order.price <= limit(order))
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
    /// The blacksmith has this tool.
    Forge(&'static str),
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
            let worn = self.worn_tier(bag, wish);
            let fits = |item: &Item| {
                wish.keys.contains(&item.key.as_str())
                    && item.tier > worn
                    && (item.tier <= PLAIN || self.main.is_some())
            };
            let (slot, _) = bag
                .carried()
                .filter(|(_, item)| fits(item))
                .max_by_key(|(_, item)| item.tier)?;
            Some((slot.clone(), wish.slot))
        })
    }

    /// What a new piece has to beat. A tool replaces a sword, but armour of
    /// another kind stays on, and a trader keeps what it has.
    fn worn_tier(&self, bag: &Bag, wish: &Wish) -> i32 {
        match bag.slots.get(wish.slot) {
            None => 0,
            Some(_) if self.main.is_none() => i32::MAX,
            Some(_) if self.main.as_ref() == Some(wish) => wish.tier(bag),
            Some(item) => item.tier,
        }
    }

    /// Gear in the bag that is no better than what it wears, by slot. A trader
    /// carries gear to sell it elsewhere.
    pub fn spare(&self, bag: &Bag) -> Vec<String> {
        if self.main.is_none() || self.to_wear(bag).is_some() {
            return Vec::new();
        }
        bag.carried()
            .filter(|(_, item)| crafter::is_gear(&item.key))
            .map(|(slot, _)| slot.clone())
            .collect()
    }

    /// Whether a new piece would take the place of this one.
    pub fn rivals(&self, one: &str, other: &str) -> bool {
        self.wishes()
            .any(|wish| wish.keys.contains(&one) && wish.keys.contains(&other))
    }

    /// Whether it has what it takes to work.
    pub fn ready(&self, bag: &Bag) -> bool {
        self.main.as_ref().is_none_or(|wish| wish.worn(bag))
    }

    /// How to get the one thing it cannot work without. Its own open orders
    /// hold some of its gold.
    pub fn need(&self, bag: &Bag, book: &BTreeMap<i64, Order>, chance: Chance) -> Option<Need> {
        let main = self.main.as_ref().filter(|wish| !wish.worn(bag))?;
        let ordered: i64 = own_bids(book).map(|order| order.price).sum();
        let gold = bag.gold + ordered;
        // Woodcutters and miners need one certain tool.
        let tool = (main.keys.len() == 1).then(|| main.keys[0]);
        let offer = main.choose(0, gold, book);
        if let Some(tool) = tool {
            return Some(match offer.filter(|it| it.price <= TOOL_PRICE) {
                Some(offer) => Need::Buy(offer.into()),
                None if gold >= TOOL_PRICE => Need::Forge(tool),
                None => Need::Wait,
            });
        }
        if let Some(offer) = offer {
            return Some(Need::Buy(offer.into()));
        }
        let asked = own_bids(book).any(|order| main.keys.contains(&order.key.as_str()));
        // Any weapon will do, so ask for one that can be made.
        let (key, tier) = main.likely(0, book, chance);
        let fair = |tier| (crafter::usual_cost(key, tier) * STYLE) as i64;
        let tier = if gold >= fair(tier) { tier } else { 1 };
        Some(if !asked && gold >= fair(tier) {
            Need::Order(Purchase {
                key: key.to_string(),
                tier,
                price: fair(tier),
            })
        } else {
            Need::Wait
        })
    }

    /// A better offer for something it ordered and nobody delivered: the weapon
    /// first, then whatever it offers the least for.
    /// An order for something nobody can find the ingredient for makes way for
    /// one that somebody can make.
    pub fn raise(
        &self,
        bag: &Bag,
        book: &BTreeMap<i64, Order>,
        chance: Chance,
    ) -> Option<Purchase> {
        let odds = |key: &str, tier: i32| {
            if crafter::within_reach(key, tier, book) {
                return 1.0;
            }
            crafter::ingredient(key, tier).map_or(0.0, |part| chance(part, tier))
        };
        let hopeless = own_bids(book).filter(|it| odds(&it.key, it.tier) <= 0.0);
        let swap = hopeless.filter_map(|order| {
            let same = |wish: &&Wish| wish.keys.contains(&order.key.as_str());
            let wish = self.wishes().find(same)?;
            let (key, tier) = wish.likely(self.worn_tier(bag, wish), book, chance);
            let price = (crafter::usual_cost(key, tier) * STYLE) as i64;
            let purse = (bag.gold + order.price) as f64;
            let fine = odds(key, tier) > 0.0 && price as f64 <= purse * TREAT;
            fine.then(|| Purchase {
                key: key.to_string(),
                tier,
                price,
            })
        });
        if let Some(piece) = swap.into_iter().next() {
            return Some(piece);
        }
        let weapon = |order: &Order| {
            let main = self.main.as_ref();
            main.is_some_and(|wish| wish.keys.contains(&order.key.as_str()))
        };
        own_bids(book)
            .filter(|order| odds(&order.key, order.tier) > 0.0)
            .filter_map(|order| {
                let usual = crafter::usual_cost(&order.key, order.tier);
                // Its old offer comes back before it makes the new one.
                let purse = (bag.gold + order.price) as f64;
                let most = (usual * DEAREST).min(purse * TREAT);
                let price = (order.price as f64 * RAISE).min(most) as i64;
                // Small steps are not worth the walk.
                let worthwhile = price as f64 >= order.price as f64 * 1.1;
                worthwhile.then(|| {
                    let eager = order.price as f64 / usual.max(1.0);
                    let piece = Purchase {
                        price,
                        ..Purchase::from(order)
                    };
                    (!weapon(order), eager, piece)
                })
            })
            .min_by(|a, b| a.0.cmp(&b.0).then(a.1.total_cmp(&b.1)))
            .map(|(_, _, piece)| piece)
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

    /// What could be better, empty places first and then the weakest piece, with
    /// the tier to beat and the gold for it.
    fn wanted(&self, bag: &Bag) -> Vec<(&Wish, i32, i64)> {
        // A better tool does not work faster.
        let weapon = self.main.as_ref().filter(|wish| wish.keys.len() > 1);
        let mut wanted: Vec<_> = weapon
            .into_iter()
            .chain(&self.rest)
            .map(|wish| {
                let tier = self.worn_tier(bag, wish);
                (wish, tier, bag.gold - self.savings(bag, wish))
            })
            .filter(|(_, tier, gold)| *tier < 6 && *gold > 0)
            .collect();
        wanted.sort_by_key(|(_, tier, _)| *tier);
        wanted
    }

    /// The next improvement on offer that still leaves enough to replace it all.
    pub fn upgrade(&self, bag: &Bag, book: &BTreeMap<i64, Order>) -> Option<Purchase> {
        self.wanted(bag)
            .into_iter()
            .find_map(|(wish, tier, gold)| wish.choose(tier, gold, book))
            .map(Purchase::from)
    }

    /// Something better that nobody sells, for the crafters to make.
    pub fn commission(
        &self,
        bag: &Bag,
        book: &BTreeMap<i64, Order>,
        chance: Chance,
    ) -> Option<Purchase> {
        if self.main.is_none() || own_bids(book).count() >= BIDS {
            return None;
        }
        self.wanted(bag).into_iter().find_map(|(wish, tier, gold)| {
            let asked = own_bids(book).any(|order| wish.keys.contains(&order.key.as_str()));
            let (key, tier) = wish.likely(tier, book, chance);
            let price = (crafter::usual_cost(key, tier) * STYLE) as i64;
            let fine = !asked && price > 0 && price as f64 <= gold as f64 * TREAT;
            fine.then(|| Purchase {
                key: key.to_string(),
                tier,
                price,
            })
        })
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
            let piece = match outfit.need(bag, book, &|_, _| 0.0) {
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
        assert_eq!(outfit.need(&bag, &full(), &|_, _| 0.0), None);
        assert_eq!(outfit.upgrade(&bag, &full()), None);
    }

    #[test]
    fn a_robbed_miner_goes_to_the_blacksmith() {
        let miner = Outfit::new(trade::find("ore").unwrap(), 0);
        let mut bag = Bag {
            gold: 20,
            ..Bag::default()
        };
        // A sword does not mine.
        put(&mut bag, "main_hand", "arming_sword");
        assert!(!miner.ready(&bag));
        assert_eq!(
            miner.need(&bag, &BTreeMap::new(), &|_, _| 0.0),
            Some(Need::Wait)
        );
        bag.gold = 200;
        let forge = Some(Need::Forge("pickaxe"));
        assert_eq!(miner.need(&bag, &BTreeMap::new(), &|_, _| 0.0), forge);
        // A crafter only gets the sale for less.
        assert_eq!(
            miner.need(&bag, &book(&[("pickaxe", 1, 120)]), &|_, _| 0.0),
            forge
        );
        let offers = book(&[("mace", 1, 5), ("pickaxe", 1, 90)]);
        let Some(Need::Buy(piece)) = miner.need(&bag, &offers, &|_, _| 0.0) else {
            panic!("does not buy the tool");
        };
        assert_eq!((piece.key.as_str(), piece.price), ("pickaxe", 90));
    }

    #[test]
    fn a_hunter_orders_any_weapon_that_can_be_made() {
        let hunter = Outfit::new(trade::find("essence").unwrap(), 0);
        let mut bag = Bag {
            gold: 2000,
            ..Bag::default()
        };
        let mut offers = book(&[("stone_knuckle", 1, 30)]);
        let Some(Need::Order(piece)) = hunter.need(&bag, &offers, &|_, _| 0.0) else {
            panic!("does not ask for a weapon");
        };
        assert!(crafter::within_reach(&piece.key, 1, &offers));
        // It waits for its order, and takes an offer as soon as there is one.
        let mut mine = book(&[("x", 1, 1), (piece.key.as_str(), 1, piece.price)]).split_off(&2);
        let order = mine.get_mut(&2).unwrap();
        (order.sell, order.mine) = (false, true);
        offers.extend(mine);
        bag.gold -= piece.price;
        assert_eq!(hunter.need(&bag, &offers, &|_, _| 0.0), Some(Need::Wait));
        offers.insert(9, book(&[("katana", 1, 120)]).remove(&1).unwrap());
        assert!(matches!(
            hunter.need(&bag, &offers, &|_, _| 0.0),
            Some(Need::Buy(_))
        ));
    }

    #[test]
    fn a_hunter_with_gold_replaces_its_gear_with_better_pieces() {
        let hunter = Outfit::new(trade::find("essence").unwrap(), 0);
        let mut bag = Bag {
            gold: 20_000,
            ..Bag::default()
        };
        dress(&hunter, &mut bag, &full());
        let weapon = bag.slots["main_hand"].key.clone();
        let Some(order) = hunter.commission(&bag, &full(), &|_, _| 0.0) else {
            panic!("does not ask for anything better");
        };
        assert_eq!(
            (order.key.as_str(), order.tier),
            (hunter.main.as_ref().unwrap().keys[0], 2)
        );
        let price = (crafter::usual_cost("katana", 2) * 1.2) as i64;
        let offers = book(&[("katana", 1, 90), ("katana", 2, price)]);
        let piece = hunter.upgrade(&bag, &offers).unwrap();
        assert_eq!((piece.key.as_str(), piece.tier), ("katana", 2));
        let mut better = bag.slots["main_hand"].clone();
        (better.key, better.tier) = (piece.key, piece.tier);
        bag.slots.insert("3".to_string(), better.clone());
        assert!(hunter.spare(&bag).is_empty());
        assert_eq!(hunter.to_wear(&bag), Some(("3".to_string(), "main_hand")));
        let old = bag.slots.insert("main_hand".to_string(), better).unwrap();
        assert_eq!(old.key, weapon);
        bag.slots.insert("3".to_string(), old);
        // The old one goes to the auction house and is not put on again.
        assert_eq!(hunter.to_wear(&bag), None);
        assert_eq!(hunter.spare(&bag), ["3"]);
        bag.gold = 300;
        assert_eq!(hunter.commission(&bag, &offers, &|_, _| 0.0), None);
    }

    #[test]
    fn a_hunter_orders_what_can_be_found_and_offers_more_and_more() {
        let hunter = Outfit::new(trade::find("essence").unwrap(), 0);
        let mut bag = Bag {
            gold: 8000,
            ..Bag::default()
        };
        // Only crocodiles are within reach.
        let chance = |key: &str, tier: i32| match (key, tier) {
            ("longblade_spine", 2) => 0.004,
            ("longblade_spine", 1) => 0.0005,
            _ => 0.0,
        };
        let none = BTreeMap::new();
        let Some(Need::Order(first)) = hunter.need(&bag, &none, &chance) else {
            panic!("does not ask for a weapon");
        };
        assert_eq!((first.key.as_str(), first.tier), ("longsword", 2));
        // Without the gold for that it asks for a plain one.
        bag.gold = 250;
        let Some(Need::Order(plain)) = hunter.need(&bag, &none, &chance) else {
            panic!("does not ask for a weapon");
        };
        assert_eq!((plain.key.as_str(), plain.tier), ("longsword", 1));
        bag.gold = 8000;
        let mut orders = book(&[("longsword", 2, first.price)]);
        let mut offered = first.price;
        for _ in 0..20 {
            let order = orders.get_mut(&1).unwrap();
            (order.sell, order.mine, order.price) = (false, true, offered);
            bag.gold = 8000 - offered;
            let Some(more) = hunter.raise(&bag, &orders, &chance) else {
                break;
            };
            assert_eq!(more.key, "longsword");
            assert!(more.price > offered);
            offered = more.price;
        }
        // What nobody can make is not worth waiting for.
        bag.gold = 8000;
        let mut old = book(&[("katana", 1, 150)]);
        let order = old.get_mut(&1).unwrap();
        (order.sell, order.mine) = (false, true);
        let swap = hunter.raise(&bag, &old, &chance).unwrap();
        assert_eq!((swap.key.as_str(), swap.tier), ("longsword", 2));
        // It keeps most of its gold.
        assert!(offered > first.price * 2 && offered <= 3200, "{offered}");
        bag.gold = 8000 - offered;
        assert!(hunter.raise(&bag, &orders, &chance).is_none());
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
        let price = |gold| wish.choose(0, gold, &offers).map(|order| order.price);
        assert_eq!(price(50), None);
        // Its favourite may cost a little more.
        assert_eq!(price(120), Some(110));
        assert_eq!(price(5000), Some(300));
        assert_eq!(wish.choose(0, 5000, &book(&[("cloth_robe", 1, 900)])), None);
    }
}
