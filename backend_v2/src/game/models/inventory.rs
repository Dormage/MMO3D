//! Bag, worn equipment, bank vault, and ground drops.
//!
//! This module owns item state and the pure rules that change it. Persistence
//! and world checks stay in the inventory event handlers; the functions here
//! receive the few facts they need and never open the database.

use std::collections::{BTreeMap, HashSet};

use indexmap::IndexMap;
use rand::Rng;
use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::content::items::{self, ItemCatalog, OfferGroup};
use crate::game::models::nav::Point;
use crate::storage::market::{MarketType, Sale};

pub const BAG: usize = items::BAG;
pub const BANK: usize = items::BANK;

/// One character's live inventory. `audit_reason` is the label written with
/// the next committed revision, matching Java's per-command field.
#[derive(Debug, Clone)]
pub struct Inventory {
    pub id: i64,
    pub bag: Bag,
    pub audit_reason: String,
}

impl Inventory {
    pub fn new(id: i64, bag: Bag) -> Self {
        Self {
            id,
            bag,
            audit_reason: "inventory_updated".to_string(),
        }
    }

    pub fn revision(&self) -> i64 {
        self.bag.rev
    }

    /// Serialize the bag in the wrapper Java sends as `INVENTORY_UPDATE`.
    /// `quotes` is present only at the Black Market.
    pub fn snapshot_json(&self, message: &str, quotes: Option<BTreeMap<String, i64>>) -> String {
        let mut state = serde_json::to_value(&self.bag).expect("bag serializes");
        if let Some(quotes) = quotes {
            state.as_object_mut().expect("bag is an object").insert(
                "marketQuotes".to_string(),
                serde_json::to_value(quotes).expect("quotes serialize"),
            );
        }
        #[derive(Serialize)]
        struct Snapshot<'a> {
            state: &'a serde_json::Value,
            message: &'a str,
        }
        serde_json::to_string(&Snapshot {
            state: &state,
            message,
        })
        .expect("snapshot serializes")
    }

    /// Serialize the receipt packet Java sends after an auction settlement.
    /// The state field is the full bag, and the receipt carries the remaining
    /// quantity and total gold moved by the command.
    pub fn receipt_json(&self, left: i32, paid: i64) -> String {
        #[derive(Serialize)]
        struct Receipt {
            left: i32,
            paid: i64,
        }
        #[derive(Serialize)]
        struct Body<'a> {
            state: &'a Bag,
            message: &'a str,
            receipt: Receipt,
        }
        serde_json::to_string(&Body {
            state: &self.bag,
            message: "",
            receipt: Receipt { left, paid },
        })
        .expect("receipt serializes")
    }

    pub fn market_slots(
        &self,
        items: &ItemCatalog,
    ) -> Result<BTreeMap<String, MarketType>, String> {
        let mut slots = BTreeMap::new();
        for (slot, item) in &self.bag.slots {
            if numbered(slot, BAG) && item.instance_id.is_some() {
                slots.insert(slot.clone(), market_type(items, &item.key, item.tier)?);
            }
        }
        Ok(slots)
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BagItem {
    pub uid: i64,
    pub key: String,
    pub tier: i32,
    pub count: i32,
    pub definition: i32,
    #[serde(
        default,
        rename = "instanceId",
        skip_serializing_if = "Option::is_none"
    )]
    pub instance_id: Option<String>,
    #[serde(default, rename = "craftedBy", skip_serializing_if = "Option::is_none")]
    pub crafted_by: Option<String>,
}

impl BagItem {
    pub fn quantity(&self, count: i32) -> Self {
        Self {
            count,
            ..self.clone()
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Drop {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub item: Option<BagItem>,
    pub region: String,
    pub point: Point,
    pub anchor: Point,
    pub expires: i64,
    pub gold: i32,
}

/// JSON field order and omitted nulls match Gson serialization of `Bag`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Bag {
    #[serde(default)]
    pub rev: i64,
    #[serde(default)]
    pub serial: i64,
    #[serde(default)]
    pub gold: i64,
    #[serde(default)]
    pub bank_gold: i64,
    #[serde(default, rename = "milledAt")]
    pub milled_at: i64,
    #[serde(default, rename = "millYield", skip_serializing_if = "Option::is_none")]
    pub mill_yield: Option<Vec<i32>>,
    #[serde(
        default,
        rename = "metalYield",
        skip_serializing_if = "Option::is_none"
    )]
    pub metal_yield: Option<Vec<i32>>,
    #[serde(
        default,
        rename = "essenceYield",
        skip_serializing_if = "Option::is_none"
    )]
    pub essence_yield: Option<Vec<i32>>,
    #[serde(default)]
    pub slots: IndexMap<String, BagItem>,
    #[serde(default)]
    pub vault: IndexMap<String, BagItem>,
    #[serde(default)]
    pub drops: IndexMap<i64, Drop>,
}

impl Bag {
    pub fn starter(items: &ItemCatalog) -> Result<Self, String> {
        let mut seed = Self::default();
        let sword = seed.mint("arming_sword", 1, 1, items)?;
        seed.slots.insert("main_hand".to_string(), sword);
        for row in items.starter() {
            let slot = free(&seed.slots, BAG)?;
            let item = seed.mint(&row.key, row.tier, row.count, items)?;
            seed.slots.insert(slot, item);
        }
        Ok(seed)
    }

    pub fn equipment(&self) -> BTreeMap<String, BagItem> {
        let mut gear = BTreeMap::new();
        for (slot, item) in &self.slots {
            if !numbered(slot, BAG) {
                gear.insert(slot.clone(), item.clone());
            }
        }
        gear
    }

    pub fn preview(
        snapshot: Option<&str>,
        items: &ItemCatalog,
    ) -> Result<BTreeMap<String, BagItem>, String> {
        match snapshot {
            Some(snapshot) => {
                let bag: Bag = serde_json::from_str(snapshot).map_err(|error| error.to_string())?;
                Ok(bag.equipment())
            }
            None => Ok(Self::starter(items)?.equipment()),
        }
    }

    pub fn mint(
        &mut self,
        key: &str,
        tier: i32,
        count: i32,
        items: &ItemCatalog,
    ) -> Result<BagItem, String> {
        require(count > 0 && count <= items.limit(key), "Invalid quantity.")?;
        self.serial += 1;
        let definition = items.definition(key, tier)?;
        Ok(BagItem {
            uid: self.serial,
            key: key.to_string(),
            tier,
            count,
            definition,
            instance_id: None,
            crafted_by: None,
        })
    }

    pub fn expire(&mut self, now: i64) {
        self.drops.retain(|_, drop| drop.expires > now);
    }

    pub fn pickup(
        &mut self,
        action: &str,
        drop_id: i64,
        in_reach: &[i64],
        items: &ItemCatalog,
    ) -> Result<(), String> {
        require(
            !in_reach.is_empty() && (action != "pickup" || in_reach.contains(&drop_id)),
            "Drop unavailable or out of reach.",
        )?;
        for key in in_reach {
            if action == "pickup" && *key != drop_id {
                continue;
            }
            let drop = self
                .drops
                .shift_remove(key)
                .ok_or_else(|| "Drop unavailable or out of reach.".to_string())?;
            if let Some(item) = drop.item {
                store_item(&mut self.slots, item, BAG, items)?;
            }
            self.gold += i64::from(drop.gold);
        }
        Ok(())
    }

    pub fn bank(
        &mut self,
        command: &Command,
        near_banker: bool,
        items: &ItemCatalog,
    ) -> Result<(), String> {
        require(
            command.bank.as_deref() == Some("BANK_CITY_1") && near_banker,
            "Move closer to the banker.",
        )?;
        if command.action.as_deref() == Some("bank_gold") {
            let deposit = command.deposit;
            let available = match deposit {
                Some(true) => self.gold,
                Some(false) => self.bank_gold,
                None => 0,
            };
            require(
                deposit.is_some() && command.amount > 0 && command.amount <= available,
                "Invalid gold amount.",
            )?;
            let delta = if deposit == Some(true) {
                command.amount
            } else {
                -command.amount
            };
            self.gold -= delta;
            self.bank_gold += delta;
            return Ok(());
        }
        require(
            (command.from == 0 || command.from == 1)
                && (command.to == 0 || command.to == 1)
                && numbered(&command.src, if command.from == 0 { BAG } else { BANK }),
            "Invalid bank transfer.",
        )?;
        let capacity = if command.to == 0 { BAG } else { BANK };
        match (command.from, command.to) {
            (0, 0) => {
                owned(&self.slots, command)?;
                require(numbered(&command.dest, capacity), "Invalid destination.")?;
                transfer_within(&mut self.slots, &command.src, &command.dest, items)
            }
            (1, 1) => {
                owned(&self.vault, command)?;
                require(numbered(&command.dest, capacity), "Invalid destination.")?;
                transfer_within(&mut self.vault, &command.src, &command.dest, items)
            }
            (0, 1) => {
                let item = owned(&self.slots, command)?.clone();
                if command.dest.is_empty() {
                    self.slots.shift_remove(&command.src);
                    store_item(&mut self.vault, item, capacity, items)?;
                } else {
                    require(numbered(&command.dest, capacity), "Invalid destination.")?;
                    transfer_between(
                        &mut self.slots,
                        &command.src,
                        &mut self.vault,
                        &command.dest,
                        items,
                    )?;
                }
                Ok(())
            }
            (1, 0) => {
                let item = owned(&self.vault, command)?.clone();
                if command.dest.is_empty() {
                    self.vault.shift_remove(&command.src);
                    store_item(&mut self.slots, item, capacity, items)?;
                } else {
                    require(numbered(&command.dest, capacity), "Invalid destination.")?;
                    transfer_between(
                        &mut self.vault,
                        &command.src,
                        &mut self.slots,
                        &command.dest,
                        items,
                    )?;
                }
                Ok(())
            }
            _ => Err("Invalid bank transfer.".to_string()),
        }
    }

    pub fn refine_station(
        &mut self,
        action: &str,
        station: i32,
        now: i64,
        near_station: bool,
        random: &mut impl Rng,
        items: &ItemCatalog,
    ) -> Result<(), String> {
        let recipe = items.station(action).ok_or_else(|| action.to_string())?;
        let rules = items.refinement();
        let index = station - recipe.first;
        require(
            index >= 0 && (index as usize) < rules.chances.len() && near_station,
            "Move closer to the station.",
        )?;
        require(
            now - self.milled_at >= rules.duration_ms,
            "Refining is still in progress.",
        )?;
        require(self.gold >= recipe.gold, "Not enough gold.")?;
        consume(self, &recipe.input, 1, 1, false)?;
        self.gold -= recipe.gold;
        let chances = &rules.chances[index as usize];
        let mut results = vec![0; chances.len()];
        match action {
            "mill_wood" => self.mill_yield = Some(results.clone()),
            "smelt_ore" => self.metal_yield = Some(results.clone()),
            "refine_essence" => self.essence_yield = Some(results.clone()),
            _ => return Err(action.to_string()),
        }
        self.milled_at = now;
        // Reserve space for every possible result before rolling.
        let mut space = self.slots.clone();
        for (slot, key) in recipe.outputs.iter().enumerate() {
            let amount = rules.amounts[slot];
            let item = BagItem {
                uid: 0,
                key: key.clone(),
                tier: (slot + 1) as i32,
                count: amount,
                definition: items.definition(key, (slot + 1) as i32)?,
                instance_id: None,
                crafted_by: None,
            };
            store_item(&mut space, item, BAG, items)?;
        }
        for (slot, chance) in chances.iter().enumerate() {
            if random.random::<f64>() * 100.0 >= *chance {
                continue;
            }
            let key = &recipe.outputs[slot];
            let amount = rules.amounts[slot];
            results[slot] = amount;
            let produced = self.mint(key, (slot + 1) as i32, amount, items)?;
            store_item(&mut self.slots, produced, BAG, items)?;
        }
        match action {
            "mill_wood" => self.mill_yield = Some(results),
            "smelt_ore" => self.metal_yield = Some(results),
            "refine_essence" => self.essence_yield = Some(results),
            _ => {}
        }
        Ok(())
    }

    pub fn trade<F>(
        &mut self,
        command: &Command,
        near_station: bool,
        at_market: bool,
        username: F,
        items: &ItemCatalog,
    ) -> Result<TradeOutcome, String>
    where
        F: FnOnce() -> Result<String, String>,
    {
        let action = command.action.as_deref().unwrap_or("");
        let smith = command.station == 107;
        let bench = action == "craft" || action == "refine";
        let station = if bench {
            102
        } else if smith {
            107
        } else {
            101
        };
        require(
            command.station == station
                && (!smith || command.shop.as_deref() == Some("starter_blacksmith"))
                && near_station,
            "Visit the correct station.",
        )?;
        let dealer = station == 101 && at_market;
        require(
            !dealer || action == "sell",
            "The Black Market only buys gear.",
        )?;
        if action == "sell" {
            let item = owned(&self.slots, command)?.clone();
            require(
                item.key != "venom_extractor",
                "Jernej needs this extractor.",
            )?;
            require(numbered(&command.src, BAG), "Choose a bag slot.")?;
            require(
                !dealer || !items.slot_for_key(&item.key)?.is_empty(),
                "The Black Market only buys gear.",
            )?;
            if dealer && item.instance_id.is_some() {
                require(
                    item.count == 1 && command.price > 0,
                    "Refresh the Black Market offer.",
                )?;
                let sale = Sale {
                    market_type: market_type(items, &item.key, item.tier)?,
                    uuid: item.instance_id.clone().expect("checked above"),
                    price: i64::from(command.price),
                };
                take(&mut self.slots, &command.src, 1)?;
                self.gold += i64::from(command.price);
                return Ok(TradeOutcome {
                    sale: Some(sale),
                    audit_reason: Some("black_market_sale"),
                });
            }
            let audit_reason = if smith { "smith_sale" } else { "trader_sale" };
            take(&mut self.slots, &command.src, 1)?;
            self.gold += match item.key.as_str() {
                "straight_guard" => 2,
                "razor_fang" => 4,
                "longblade_spine" => 6,
                _ => 5 * i64::from(item.tier),
            };
            return Ok(TradeOutcome {
                sale: None,
                audit_reason: Some(audit_reason),
            });
        }
        let group = match action {
            "craft" => OfferGroup::Recipes,
            "refine" => OfferGroup::Refine,
            _ if smith => OfferGroup::SmithStock,
            _ => OfferGroup::Stock,
        };
        let offers = items.offers(group);
        let offer_name = command
            .offer
            .as_deref()
            .ok_or_else(|| "Unknown offer.".to_string())?;
        let offer = offers
            .get(offer_name)
            .ok_or_else(|| "Unknown offer.".to_string())?;
        if bench {
            let cost = &offer
                .cost
                .clone()
                .ok_or_else(|| "Unknown offer.".to_string())?;
            for (key, count) in cost {
                consume(
                    self,
                    key,
                    items::ingredient_tier(key, offer.tier),
                    *count,
                    false,
                )?;
            }
        } else {
            let price = i64::from(offer.price.ok_or_else(|| "Unknown offer.".to_string())?);
            require(self.gold >= price, "Not enough gold.")?;
            self.gold -= price;
        }
        let mut product = self.mint(&offer.key, offer.tier, 1, items)?;
        if action == "craft" {
            require(
                items.limit(&product.key) == 1,
                "Crafted gear must be unique.",
            )?;
            product.instance_id = Some(crate::ids::uuid_v4());
            product.crafted_by = Some(username()?);
        }
        if smith && !command.dest.is_empty() {
            let old = self.slots.get(&command.dest).cloned();
            let valid = numbered(&command.dest, BAG)
                && match &old {
                    None => true,
                    Some(old) => {
                        merge(&product, Some(old), items) && old.count < items.limit(&old.key)
                    }
                };
            require(valid, "Choose an empty slot or a matching stack.")?;
            if let Some(mut old) = old {
                old.count += 1;
                self.slots.insert(command.dest.clone(), old);
            } else {
                self.slots.insert(command.dest.clone(), product);
            }
        } else {
            store_item(&mut self.slots, product, BAG, items)?;
        }
        Ok(TradeOutcome::default())
    }

    pub fn drop_item(
        &mut self,
        command: &Command,
        region: &str,
        position: Point,
        anchor: Point,
        now: i64,
    ) -> Result<(), String> {
        let item = owned(&self.slots, command)?.clone();
        require(
            item.key != "venom_extractor",
            "Jernej needs this extractor.",
        )?;
        require(numbered(&command.src, BAG), "Unequip that item first.")?;
        self.slots.shift_remove(&command.src);
        self.serial += 1;
        self.drops.insert(
            self.serial,
            Drop {
                item: Some(item),
                region: region.to_string(),
                point: position,
                anchor,
                expires: now + 90_000,
                gold: 0,
            },
        );
        Ok(())
    }

    pub fn split(&mut self, command: &Command, items: &ItemCatalog) -> Result<(), String> {
        let item = owned(&self.slots, command)?.clone();
        require(
            numbered(&command.src, BAG)
                && command.amount > 0
                && command.amount < i64::from(item.count),
            "Invalid split.",
        )?;
        take(&mut self.slots, &command.src, command.amount as i32)?;
        let slot = free(&self.slots, BAG)?;
        let produced = self.mint(&item.key, item.tier, command.amount as i32, items)?;
        self.slots.insert(slot, produced);
        Ok(())
    }

    pub fn move_item(&mut self, command: &Command, items: &ItemCatalog) -> Result<(), String> {
        let item = owned(&self.slots, command)?.clone();
        let mut dest = command.dest.clone();
        let bag = numbered(&command.src, BAG);
        match command.action.as_deref().unwrap_or("") {
            "move" => require(bag && numbered(&dest, BAG), "Choose a bag slot.")?,
            "equip" => {
                if dest.is_empty() {
                    dest = items.slot_for_key(&item.key)?;
                    if dest == "ring"
                        && self.slots.contains_key("ring")
                        && !self.slots.contains_key("ring2")
                    {
                        dest = "ring2".to_string();
                    }
                }
                require(!numbered(&dest, BAG), "Choose an equipment slot.")?;
            }
            "unequip" => {
                if dest.is_empty() {
                    dest = free(&self.slots, BAG)?;
                }
                require(!bag && numbered(&dest, BAG), "Choose a bag slot.")?;
            }
            _ => return Err("Unknown inventory operation.".to_string()),
        }
        let destination_item = self.slots.get(&dest);
        require(
            fits(&dest, &item, items)
                && (destination_item.is_none()
                    || fits(
                        &command.src,
                        destination_item.expect("checked above"),
                        items,
                    )),
            "Choose a compatible slot.",
        )?;
        transfer_within(&mut self.slots, &command.src, &dest, items)?;
        require(
            self.slots.contains_key("main_hand"),
            "Swap in another main hand first.",
        )?;
        if let Some(main) = self.slots.get("main_hand")
            && self.slots.contains_key("off_hand")
            && !items::is_one_hand(&main.key)
        {
            require(
                command.src == "main_hand" || dest == "main_hand",
                "Equip a one-handed weapon first.",
            )?;
            let slot = free(&self.slots, BAG)?;
            let off = self.slots.shift_remove("off_hand").expect("checked above");
            self.slots.insert(slot, off);
        }
        Ok(())
    }

    pub fn admin_give_item(
        &mut self,
        key: &str,
        tier: i32,
        count: i32,
        items: &ItemCatalog,
    ) -> Result<(), String> {
        require(
            (1..=99).contains(&count),
            "Quantity must be between 1 and 99.",
        )?;
        let item = self.mint(key, tier, count, items)?;
        store_item(&mut self.slots, item, BAG, items)
    }

    pub fn admin_adjust_gold(&mut self, amount: i64) -> Result<(), String> {
        require(
            amount != 0 && (-1_000_000_000..=1_000_000_000).contains(&amount),
            "Gold adjustment must be between 1 and 1,000,000,000.",
        )?;
        let next = self.gold.checked_add(amount);
        require(
            next.is_some_and(|value| value >= 0),
            "Gold balance is outside the supported range.",
        )?;
        self.gold = next.expect("checked above");
        Ok(())
    }
}

#[derive(Debug, Clone, Default, PartialEq)]
pub struct TradeOutcome {
    pub sale: Option<Sale>,
    pub audit_reason: Option<&'static str>,
}

/// Mirrors the subset of Java `InventoryService.Command` that reaches the bag.
#[derive(Debug, Clone, Deserialize)]
pub struct Command {
    #[serde(default)]
    pub action: Option<String>,
    #[serde(default)]
    pub src: String,
    #[serde(default)]
    pub dest: String,
    #[serde(default)]
    pub key: String,
    #[serde(default)]
    pub bank: Option<String>,
    #[serde(default)]
    pub shop: Option<String>,
    #[serde(default)]
    pub offer: Option<String>,
    #[serde(default)]
    pub rev: Option<i64>,
    #[serde(default)]
    pub uid: i64,
    #[serde(default)]
    pub drop_id: i64,
    #[serde(default)]
    pub amount: i64,
    #[serde(default = "minus_one")]
    pub from: i32,
    #[serde(default = "minus_one")]
    pub to: i32,
    #[serde(default)]
    pub station: i32,
    #[serde(default)]
    pub npc: i32,
    #[serde(default)]
    pub count: i32,
    #[serde(default)]
    pub price: i32,
    #[serde(default)]
    pub tier: i32,
    #[serde(default)]
    pub id: i32,
    #[serde(default)]
    pub deposit: Option<bool>,
    #[serde(default)]
    pub sell: Option<bool>,
}

impl Default for Command {
    fn default() -> Self {
        Self {
            action: None,
            src: String::new(),
            dest: String::new(),
            key: String::new(),
            bank: None,
            shop: None,
            offer: None,
            rev: None,
            uid: 0,
            drop_id: 0,
            amount: 0,
            from: -1,
            to: -1,
            station: 0,
            npc: 0,
            count: 0,
            price: 0,
            tier: 0,
            id: 0,
            deposit: None,
            sell: None,
        }
    }
}

fn minus_one() -> i32 {
    -1
}

/// Parse an inventory request with the field rules of Gson filling Java's
/// `Command` class. Missing fields keep the class initializers, JSON null
/// leaves primitive defaults alone, and numbers or booleans coerce to strings.
pub fn parse_command(value: &Value) -> Option<Command> {
    let object = value.as_object()?;
    Some(Command {
        action: optional_string(object, "action")?,
        src: required_string(object, "src", "")?,
        dest: required_string(object, "dest", "")?,
        key: required_string(object, "key", "")?,
        bank: optional_string(object, "bank")?,
        shop: optional_string(object, "shop")?,
        offer: optional_string(object, "offer")?,
        rev: optional_i64(object, "rev")?,
        uid: integer_i64(object, "uid", 0)?,
        drop_id: integer_i64(object, "drop_id", 0)?,
        amount: integer_i64(object, "amount", 0)?,
        from: integer_i32(object, "from", -1)?,
        to: integer_i32(object, "to", -1)?,
        station: integer_i32(object, "station", 0)?,
        npc: integer_i32(object, "npc", 0)?,
        count: integer_i32(object, "count", 0)?,
        price: integer_i32(object, "price", 0)?,
        tier: integer_i32(object, "tier", 0)?,
        id: integer_i32(object, "id", 0)?,
        deposit: optional_bool(object, "deposit")?,
        sell: optional_bool(object, "sell")?,
    })
}

fn optional_string(
    object: &serde_json::Map<String, Value>,
    key: &str,
) -> Option<Option<String>> {
    match object.get(key) {
        None => Some(None),
        Some(value) => crate::game::models::gson::string(value),
    }
}

fn required_string(
    object: &serde_json::Map<String, Value>,
    key: &str,
    default: &str,
) -> Option<String> {
    match object.get(key) {
        None => Some(default.to_string()),
        Some(value) => crate::game::models::gson::string(value)?,
    }
}

fn integer_i64(object: &serde_json::Map<String, Value>, key: &str, default: i64) -> Option<i64> {
    match object.get(key) {
        None | Some(Value::Null) => Some(default),
        Some(value) => crate::game::models::gson::i64(value),
    }
}

fn integer_i32(object: &serde_json::Map<String, Value>, key: &str, default: i32) -> Option<i32> {
    match object.get(key) {
        None | Some(Value::Null) => Some(default),
        Some(value) => crate::game::models::gson::i32(value),
    }
}

fn optional_i64(object: &serde_json::Map<String, Value>, key: &str) -> Option<Option<i64>> {
    match object.get(key) {
        None | Some(Value::Null) => Some(None),
        Some(value) => Some(Some(crate::game::models::gson::i64(value)?)),
    }
}

fn optional_bool(object: &serde_json::Map<String, Value>, key: &str) -> Option<Option<bool>> {
    match object.get(key) {
        None | Some(Value::Null) => Some(None),
        Some(value) => Some(Some(crate::game::models::gson::boolean(value)?)),
    }
}

pub fn require(valid: bool, reason: &str) -> Result<(), String> {
    if valid {
        Ok(())
    } else {
        Err(reason.to_string())
    }
}

pub fn numbered(value: &str, capacity: usize) -> bool {
    if value.is_empty()
        || value.len() > 2
        || !value.bytes().all(|byte| byte.is_ascii_digit())
        || (value.len() > 1 && value.starts_with('0'))
    {
        return false;
    }
    value.parse::<usize>().is_ok_and(|slot| slot < capacity)
}

pub fn free(slots: &IndexMap<String, BagItem>, capacity: usize) -> Result<String, String> {
    for slot in 0..capacity {
        let name = slot.to_string();
        if !slots.contains_key(&name) {
            return Ok(name);
        }
    }
    Err(if capacity == BAG {
        "Make room in your bag.".to_string()
    } else {
        "The bank is full.".to_string()
    })
}

pub fn owned<'a>(
    slots: &'a IndexMap<String, BagItem>,
    command: &Command,
) -> Result<&'a BagItem, String> {
    let item = slots.get(&command.src);
    require(
        item.is_some_and(|item| item.uid == command.uid),
        "That item moved.",
    )?;
    Ok(item.expect("checked above"))
}

pub fn merge(a: &BagItem, b: Option<&BagItem>, items: &ItemCatalog) -> bool {
    b.is_some_and(|b| a.key == b.key && a.tier == b.tier && items.limit(&a.key) > 1)
}

pub fn store_item(
    slots: &mut IndexMap<String, BagItem>,
    mut item: BagItem,
    capacity: usize,
    items: &ItemCatalog,
) -> Result<(), String> {
    for other in slots.values_mut() {
        if !merge(&item, Some(other), items) {
            continue;
        }
        let room = (items.limit(&item.key) - other.count).max(0);
        let moved = item.count.min(room);
        other.count += moved;
        item.count -= moved;
        if item.count == 0 {
            return Ok(());
        }
    }
    let slot = free(slots, capacity)?;
    slots.insert(slot, item);
    Ok(())
}

pub fn take(
    slots: &mut IndexMap<String, BagItem>,
    src: &str,
    count: i32,
) -> Result<BagItem, String> {
    let item = slots.get(src).cloned();
    require(
        count > 0 && item.as_ref().is_some_and(|item| count <= item.count),
        "Invalid quantity.",
    )?;
    let item = item.expect("checked above");
    if item.count == count {
        slots.shift_remove(src);
    } else {
        slots.insert(src.to_string(), item.quantity(item.count - count));
    }
    Ok(item)
}

pub fn consume(
    bag: &mut Bag,
    key: &str,
    tier: i32,
    mut count: i32,
    any_tier: bool,
) -> Result<BagItem, String> {
    let sources: Vec<String> = bag.slots.keys().cloned().collect();
    let mut found = None;
    for src in sources {
        let item = bag
            .slots
            .get(&src)
            .expect("source came from the same map")
            .clone();
        if !numbered(&src, BAG) || item.key != key || (!any_tier && item.tier != tier) {
            continue;
        }
        let moved = item.count.min(count);
        take(&mut bag.slots, &src, moved)?;
        count -= moved;
        if count == 0 {
            found = Some(item);
            break;
        }
    }
    found.ok_or_else(|| "Missing required items.".to_string())
}

pub fn transfer_within(
    slots: &mut IndexMap<String, BagItem>,
    src: &str,
    dest: &str,
    items: &ItemCatalog,
) -> Result<(), String> {
    require(src != dest, "Choose another slot.")?;
    let a = slots
        .get(src)
        .cloned()
        .ok_or_else(|| "That item moved.".to_string())?;
    let b = slots.get(dest).cloned();
    if merge(&a, b.as_ref(), items) {
        let b = b.expect("merge requires an item");
        let room = items.limit(&b.key) - b.count;
        let moved = a.count.min(room);
        require(moved > 0, "Stack already full.")?;
        take(slots, src, moved)?;
        let mut merged = b;
        merged.count += moved;
        slots.insert(dest.to_string(), merged);
    } else {
        if let Some(b) = b {
            slots.insert(src.to_string(), b);
        } else {
            slots.shift_remove(src);
        }
        slots.insert(dest.to_string(), a);
    }
    Ok(())
}

pub fn transfer_between(
    source: &mut IndexMap<String, BagItem>,
    src: &str,
    target: &mut IndexMap<String, BagItem>,
    dest: &str,
    items: &ItemCatalog,
) -> Result<(), String> {
    let a = source
        .get(src)
        .cloned()
        .ok_or_else(|| "That item moved.".to_string())?;
    let b = target.get(dest).cloned();
    if merge(&a, b.as_ref(), items) {
        let b = b.expect("merge requires an item");
        let room = items.limit(&b.key) - b.count;
        let moved = a.count.min(room);
        require(moved > 0, "Stack already full.")?;
        take(source, src, moved)?;
        let mut merged = b;
        merged.count += moved;
        target.insert(dest.to_string(), merged);
    } else {
        if let Some(b) = b {
            source.insert(src.to_string(), b);
        } else {
            source.shift_remove(src);
        }
        target.insert(dest.to_string(), a);
    }
    Ok(())
}

pub fn fits(slot: &str, item: &BagItem, items: &ItemCatalog) -> bool {
    if numbered(slot, BAG) {
        return true;
    }
    if slot.is_empty() {
        return false;
    }
    let expected = if slot == "ring2" { "ring" } else { slot };
    items
        .slot_for_key(&item.key)
        .is_ok_and(|actual| actual == expected)
}

pub fn market_type(items: &ItemCatalog, key: &str, tier: i32) -> Result<MarketType, String> {
    let slot = items.slot_for_key(key)?;
    let group = match slot.as_str() {
        "main_hand" => "weapon",
        "ring" | "neck" | "back" => "accessory",
        _ => "armor",
    };
    Ok(MarketType {
        key: key.to_string(),
        tier: i64::from(tier),
        group: group.to_string(),
    })
}

pub fn market_types(items: &ItemCatalog) -> Result<Vec<MarketType>, String> {
    let mut types = Vec::new();
    let mut seen = HashSet::new();
    for offer in items.offers(OfferGroup::Recipes).values() {
        let market_type = market_type(items, &offer.key, offer.tier)?;
        if seen.insert((market_type.key.clone(), market_type.tier)) {
            types.push(market_type);
        }
    }
    Ok(types)
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::*;

    fn catalog() -> ItemCatalog {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("..");
        ItemCatalog::load(
            root.join("server/inventory.json"),
            root.join("data/crafting.json"),
            root.join("data/equipment.json"),
        )
        .unwrap()
    }

    #[test]
    fn starter_matches_the_java_json_shape() {
        let items = catalog();
        let bag = Bag::starter(&items).unwrap();
        let encoded = serde_json::to_string(&bag).unwrap();
        let value: serde_json::Value = serde_json::from_str(&encoded).unwrap();
        assert_eq!(value["rev"], 0);
        assert_eq!(value["serial"], 21);
        assert_eq!(value["gold"], 0);
        assert_eq!(value["bank_gold"], 0);
        assert_eq!(value["milledAt"], 0);
        assert!(value.get("millYield").is_none());
        assert!(value.get("metalYield").is_none());
        assert!(value.get("essenceYield").is_none());
        assert_eq!(value["slots"]["main_hand"]["uid"], 1);
        assert_eq!(value["slots"]["main_hand"]["key"], "arming_sword");
        assert_eq!(value["slots"]["main_hand"]["definition"], 11000);
        assert!(value["slots"]["main_hand"].get("instanceId").is_none());
        assert_eq!(value["slots"]["0"]["uid"], 2);
        assert!(value["vault"].as_object().unwrap().is_empty());
        assert!(value["drops"].as_object().unwrap().is_empty());
    }

    #[test]
    fn point_uses_the_java_record_shape() {
        let point = Point::new(1000, -2000, 3000);
        let value = serde_json::to_value(point).unwrap();
        assert_eq!(
            value,
            serde_json::json!({"horizontal":{"x":1000,"y":-2000},"height":3000})
        );
        let decoded: Point = serde_json::from_value(value).unwrap();
        assert_eq!(decoded, point);
    }

    #[test]
    fn bag_yield_fields_use_the_java_json_names() {
        let items = catalog();
        let mut bag = Bag::default();
        bag.mill_yield = Some(vec![4, 2, 1]);
        bag.metal_yield = Some(vec![3, 5]);
        bag.essence_yield = Some(vec![1, 1, 1, 1]);
        let value = serde_json::to_value(&bag).unwrap();
        assert_eq!(value["millYield"], serde_json::json!([4, 2, 1]));
        assert_eq!(value["metalYield"], serde_json::json!([3, 5]));
        assert_eq!(value["essenceYield"], serde_json::json!([1, 1, 1, 1]));
        assert!(value.get("mill_yield").is_none());
        let decoded: Bag = serde_json::from_value(value).unwrap();
        assert_eq!(decoded, bag);
        let _ = items;
    }

    #[test]
    fn numbered_slots_accept_only_java_slot_names() {
        assert!(numbered("0", BAG));
        assert!(numbered("27", BAG));
        assert!(numbered("44", BANK));
        assert!(!numbered("28", BAG));
        assert!(!numbered("00", BAG));
        assert!(!numbered("01", BAG));
        assert!(!numbered("-1", BAG));
        assert!(!numbered("main_hand", BAG));
    }

    #[test]
    fn stack_rules_merge_materials_and_refuse_full_bags() {
        let items = catalog();
        let mut bag = Bag::default();
        let item = bag.mint("wood_log", 1, 60, &items).unwrap();
        store_item(&mut bag.slots, item.clone(), BAG, &items).unwrap();
        let item = bag.mint("wood_log", 1, 60, &items).unwrap();
        store_item(&mut bag.slots, item, BAG, &items).unwrap();
        assert_eq!(bag.slots.len(), 2);
        assert_eq!(bag.slots["0"].count, 99);
        assert_eq!(bag.slots["1"].count, 21);
    }

    #[test]
    fn trader_sale_skips_market_slot_validation() {
        let items = catalog();
        let mut bag = Bag::default();
        bag.slots.insert(
            "0".to_string(),
            BagItem {
                uid: 7,
                key: "mystery_item".to_string(),
                tier: 2,
                count: 1,
                definition: 0,
                instance_id: None,
                crafted_by: None,
            },
        );
        let command = Command {
            action: Some("sell".to_string()),
            station: 101,
            src: "0".to_string(),
            uid: 7,
            ..Command::default()
        };
        let outcome = bag
            .trade(&command, true, false, || Ok(String::new()), &items)
            .unwrap();
        assert_eq!(outcome.audit_reason, Some("trader_sale"));
        assert_eq!(bag.gold, 10);
        assert!(bag.slots.is_empty());
    }

    #[test]
    fn command_parser_matches_gson_field_coercion() {
        let value = serde_json::json!({
            "action": "bank_item",
            "src": 1,
            "dest": true,
            "key": "x",
            "uid": "7",
            "from": 1.0,
            "to": null,
            "count": "2.0",
            "deposit": "TRUE",
            "rev": "3",
        });
        let command = parse_command(&value).unwrap();
        assert_eq!(command.action.as_deref(), Some("bank_item"));
        assert_eq!(command.src, "1");
        assert_eq!(command.dest, "true");
        assert_eq!(command.key, "x");
        assert_eq!(command.uid, 7);
        assert_eq!(command.from, 1);
        assert_eq!(command.to, -1);
        assert_eq!(command.count, 2);
        assert_eq!(command.deposit, Some(true));
        assert_eq!(command.rev, Some(3));

        assert!(parse_command(&serde_json::json!({"src": null})).is_none());
        assert!(parse_command(&serde_json::json!({"uid": 1.5})).is_none());
        assert!(parse_command(&serde_json::json!({"uid": true})).is_none());
        assert_eq!(
            parse_command(&serde_json::json!({})).unwrap().to,
            -1
        );
    }

    #[test]
    fn equipment_uses_sorted_slots_and_excludes_the_bag() {
        let items = catalog();
        let bag = Bag::starter(&items).unwrap();
        let equipment = bag.equipment();
        let slots: Vec<&String> = equipment.keys().collect();
        let mut sorted = slots.clone();
        sorted.sort();
        assert_eq!(slots, sorted);
        assert!(equipment.contains_key("main_hand"));
        assert!(!equipment.contains_key("0"));
    }
}
