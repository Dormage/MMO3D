//! What a bot wears, and what it buys next. Everything here is sold by the
//! blacksmith for a fixed price.

use crate::trade::{Source, Trade};
use crate::wire::Bag;

const SWORD: Offer = offer("sword", "arming_sword", "main_hand", 12);

/// One line in the blacksmith's shop.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Offer {
    pub name: &'static str,
    pub key: &'static str,
    pub slot: &'static str,
    pub price: i64,
}

const fn offer(name: &'static str, key: &'static str, slot: &'static str, price: i64) -> Offer {
    Offer {
        name,
        key,
        slot,
        price,
    }
}

const WEAPONS: [Offer; 9] = [
    offer("axe", "waraxe", "main_hand", 25),
    offer("katana", "katana", "main_hand", 25),
    offer("scimitar", "scimitar", "main_hand", 25),
    offer("mace", "mace", "main_hand", 25),
    offer("flail", "flail", "main_hand", 25),
    offer("spear", "long_spear", "main_hand", 25),
    offer("trident", "trident", "main_hand", 25),
    offer("blade", "longsword", "main_hand", 40),
    offer("fire_staff", "loop_staff", "main_hand", 20),
];
const SHIELDS: [Offer; 4] = [
    offer("shield", "round_shield", "off_hand", 22),
    offer("aspis", "aspis", "off_hand", 22),
    offer("kite", "kite_shield", "off_hand", 22),
    offer("tower", "tower_shield", "off_hand", 22),
];
/// Chest, legs, helmet and boots of one style.
const SUITS: [[Offer; 4]; 4] = [
    [
        offer("plate_chestplate", "plate_chestplate", "chest", 20),
        offer("plate_leggings", "plate_leggings", "legs", 20),
        offer("plate_helmet", "plate_helmet", "helmet", 20),
        offer("plate_boots", "plate_boots", "boots", 20),
    ],
    [
        offer("mail_hauberk", "mail_hauberk", "chest", 20),
        offer("leggings", "mail_leggings", "legs", 38),
        offer("mail_coif", "mail_coif", "helmet", 20),
        offer("mail_boots", "mail_boots", "boots", 20),
    ],
    [
        offer("leather_tunic", "leather_tunic", "chest", 20),
        offer("leather_pants", "leather_pants", "legs", 20),
        offer("helm", "leather_helmet", "helmet", 20),
        offer("boots", "leather_boots", "boots", 18),
    ],
    [
        offer("cloth_robe", "cloth_robe", "chest", 20),
        offer("cloth_pants", "cloth_pants", "legs", 20),
        offer("cloth_hood", "cloth_hood", "helmet", 20),
        offer("cloth_shoes", "cloth_shoes", "boots", 20),
    ],
];

/// The outfit one bot saves up for, most important first.
#[derive(Debug, Clone)]
pub struct Outfit {
    /// It cannot work without this.
    main: Offer,
    /// A cheaper start when gold is short.
    spare: Option<Offer>,
    rest: Vec<Offer>,
}

impl Outfit {
    /// `taste` picks the style, so a bot keeps it for life.
    pub fn new(trade: &Trade, taste: u64) -> Self {
        let pick = |shift: u32, count: usize| (taste >> shift) as usize % count;
        let suit = SUITS[pick(0, SUITS.len())];
        let shield = SHIELDS[pick(8, SHIELDS.len())];
        if let Some(tool) = &trade.tool {
            return Self {
                main: offer(tool.offer, tool.key, "main_hand", tool.price),
                spare: None,
                // Tools take both hands, so no shield.
                rest: vec![suit[0], suit[1], suit[3], suit[2]],
            };
        }
        if trade.source == Source::Bench {
            return Self {
                main: SWORD,
                spare: None,
                rest: suit.to_vec(),
            };
        }
        Self {
            main: WEAPONS[pick(16, WEAPONS.len())],
            spare: Some(SWORD),
            rest: vec![suit[0], shield, suit[1], suit[2], suit[3]],
        }
    }

    #[cfg(test)]
    pub fn main_key(&self) -> &'static str {
        self.main.key
    }

    fn worn(bag: &Bag, slot: &str) -> Option<String> {
        bag.slots.get(slot).map(|item| item.key.clone())
    }

    /// Something in the bag that should be worn instead.
    pub fn to_wear(&self, bag: &Bag) -> Option<Offer> {
        let main = Self::worn(bag, self.main.slot);
        let wants = |piece: &&Offer| bag.count(piece.key) > 0;
        if main.as_deref() != Some(self.main.key) {
            if wants(&&self.main) {
                return Some(self.main);
            }
            if main.is_none()
                && let Some(spare) = self.spare.filter(|spare| wants(&spare))
            {
                return Some(spare);
            }
        }
        self.rest
            .iter()
            .filter(wants)
            .find(|piece| Self::worn(bag, piece.slot).is_none())
            .copied()
    }

    /// Whether it has what it takes to work.
    pub fn ready(&self, bag: &Bag) -> bool {
        Self::worn(bag, self.main.slot).is_some_and(|key| {
            key == self.main.key || self.spare.is_some_and(|spare| spare.key == key)
        })
    }

    /// The one thing it cannot work without, if it can pay for it.
    pub fn need(&self, bag: &Bag) -> Option<Offer> {
        if self.ready(bag) {
            return None;
        }
        [Some(self.main), self.spare]
            .into_iter()
            .flatten()
            .find(|piece| piece.price <= bag.gold)
    }

    /// Whether going out like this is asking for trouble.
    pub fn exposed(&self, bag: &Bag) -> bool {
        Self::worn(bag, self.main.slot).as_deref() != Some(self.main.key)
            || !bag.slots.contains_key("chest")
    }

    /// Price of the whole outfit.
    pub fn cost(&self) -> i64 {
        self.main.price + self.rest.iter().map(|piece| piece.price).sum::<i64>()
    }

    /// Gold to keep after buying `piece`: enough to buy everything again after
    /// a death. The first armour only has to leave the price of a tool.
    fn savings(&self, bag: &Bag, piece: Offer) -> i64 {
        let first = piece == self.main || Some(&piece) == self.rest.first();
        let owned = |it: &&Offer| {
            **it == piece
                || Self::worn(bag, it.slot).as_deref() == Some(it.key)
                || bag.count(it.key) > 0
        };
        let armour: i64 = self.rest.iter().filter(owned).map(|it| it.price).sum();
        self.main.price + if first { 0 } else { armour }
    }

    /// The next improvement that still leaves enough to replace it all.
    pub fn upgrade(&self, bag: &Bag) -> Option<Offer> {
        let main = Self::worn(bag, self.main.slot).as_deref() != Some(self.main.key)
            && bag.count(self.main.key) == 0;
        main.then_some(self.main)
            .into_iter()
            .chain(
                self.rest.iter().copied().filter(|piece| {
                    Self::worn(bag, piece.slot).is_none() && bag.count(piece.key) == 0
                }),
            )
            .next()
            .filter(|piece| bag.gold - piece.price >= self.savings(bag, *piece))
    }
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
            crafted: false,
        };
        bag.slots.insert(slot.to_string(), item);
    }

    /// Buy and wear until nothing changes, as the bot does.
    fn dress(outfit: &Outfit, bag: &mut Bag) {
        for _ in 0..40 {
            if let Some(piece) = outfit.to_wear(bag) {
                bag.slots.retain(|_, item| item.key != piece.key);
                put(bag, piece.slot, piece.key);
            } else if let Some(piece) = outfit.need(bag).or_else(|| outfit.upgrade(bag)) {
                bag.gold -= piece.price;
                put(bag, "0", piece.key);
            } else {
                return;
            }
        }
        panic!("never satisfied");
    }

    #[test]
    fn dresses_from_the_shop_and_keeps_savings() {
        for kind in ["wood", "ore", "essence"] {
            for taste in [0, 0x1_0203, 0xF_0F0F, u64::MAX] {
                let outfit = Outfit::new(trade::find(kind).unwrap(), taste);
                let mut bag = Bag {
                    gold: 100,
                    ..Bag::default()
                };
                put(&mut bag, "main_hand", "arming_sword");
                dress(&outfit, &mut bag);
                assert!(bag.gold >= outfit.main.price);
                assert!(outfit.ready(&bag) && !outfit.exposed(&bag));
                assert!(bag.slots.contains_key("chest"));
                bag.gold = 500;
                dress(&outfit, &mut bag);
                let shield = usize::from(kind == "essence");
                assert_eq!(bag.slots.len(), 5 + shield);
                // Killed and robbed of everything, it can dress again.
                assert!(bag.gold >= outfit.cost());
            }
        }
    }

    #[test]
    fn a_robbed_bot_starts_again_with_what_it_can_pay() {
        let hunter = Outfit::new(trade::find("essence").unwrap(), 0);
        let mut bag = Bag {
            gold: 14,
            ..Bag::default()
        };
        assert_eq!(hunter.need(&bag), Some(SWORD));
        bag.gold = 11;
        assert_eq!(hunter.need(&bag), None);
        assert!(!hunter.ready(&bag));
        let miner = Outfit::new(trade::find("ore").unwrap(), 0);
        assert_eq!(miner.need(&bag).unwrap().key, "pickaxe");
        // A sword does not mine.
        put(&mut bag, "main_hand", "arming_sword");
        assert!(!miner.ready(&bag));
    }
}
