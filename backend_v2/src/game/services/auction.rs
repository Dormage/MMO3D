//! One auction command runs in a single SQL transaction. Resting orders keep
//! price and time priority; every changed bag is saved before the transaction
//! commits.

use std::fmt;

use anyhow::Result;
use indexmap::IndexMap;

use crate::content::items::ItemCatalog;
use crate::game::models::inventory::{
    BAG, Bag, BagItem, consume, numbered, require, store_item, take,
};
use crate::storage::auction::{AuctionRepository, Order, Tx};

pub(crate) enum AuctionAction {
    Edit {
        id: i64,
        price: i32,
        count: i32,
    },
    Create {
        src: String,
        uid: i64,
        key: String,
        tier: i32,
        sell: Option<bool>,
        count: i32,
        price: i32,
    },
    Cancel {
        id: i64,
    },
    Fill {
        id: i64,
        count: i32,
    },
    Unknown,
}

pub(crate) struct Settlement {
    /// Updated bags keyed by owner. Actor comes first, then matched owners in
    /// the order their bags were first loaded.
    pub bags: IndexMap<i64, Bag>,
    pub changes: Vec<Order>,
    pub left: i32,
    pub paid: i64,
}

pub(crate) enum AuctionError {
    Invalid(String),
    Storage(anyhow::Error),
}

#[derive(Debug)]
struct Invalid(String);

impl fmt::Display for Invalid {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.0)
    }
}

impl std::error::Error for Invalid {}

fn invalid(message: impl Into<String>) -> anyhow::Error {
    Invalid(message.into()).into()
}

/// Run one command and return the committed bags and order changes.
pub(crate) fn execute(
    sim: &crate::sim::state::Sim,
    actor: i64,
    revision: i64,
    action: &AuctionAction,
) -> std::result::Result<Settlement, AuctionError> {
    let repository = AuctionRepository::new(sim.store.clone());
    let items = &sim.catalogs.items;
    let result = repository.transaction(|tx| {
        let mut actor_bag = load_bag(tx, actor)?;
        if actor_bag.rev != revision {
            return Err(invalid("Bag changed. Try again."));
        }
        let mut others = IndexMap::new();
        let mut context = Context {
            tx,
            actor,
            items,
            changes: Vec::new(),
            paid: 0,
        };
        let left = match action {
            AuctionAction::Edit { id, price, count } => {
                context.edit(&mut actor_bag, &mut others, *id, *price, *count)?
            }
            AuctionAction::Create {
                src,
                uid,
                key,
                tier,
                sell,
                count,
                price,
            } => context.create(
                &mut actor_bag,
                &mut others,
                src,
                *uid,
                key,
                *tier,
                *sell,
                *count,
                *price,
            )?,
            AuctionAction::Cancel { id } => context.cancel(&mut actor_bag, &mut others, *id)?,
            AuctionAction::Fill { id, count } => {
                context.fill(&mut actor_bag, &mut others, *id, *count)?
            }
            AuctionAction::Unknown => return Err(invalid("Invalid auction command.")),
        };

        let mut bags = IndexMap::new();
        bags.insert(actor, actor_bag);
        for (owner, bag) in others {
            bags.insert(owner, bag);
        }
        for (owner, bag) in &mut bags {
            let previous = bag.rev;
            bag.rev += 1;
            let encoded = serde_json::to_string(bag).map_err(|error| {
                eprintln!("[auction] encoding character {owner}: {error}");
                invalid("Invalid request.")
            })?;
            require(
                encoded.encode_utf16().count() <= 60_000,
                "Inventory too large for delivery.",
            )
            .map_err(invalid)?;
            save_bag(tx, *owner, previous, &encoded)?;
        }
        Ok(Settlement {
            bags,
            changes: context.changes,
            left,
            paid: context.paid,
        })
    });
    match result {
        Ok(settlement) => Ok(settlement),
        Err(error) => match error.downcast::<Invalid>() {
            Ok(invalid) => Err(AuctionError::Invalid(invalid.0)),
            Err(error) => Err(AuctionError::Storage(error)),
        },
    }
}

fn load_bag(tx: &Tx<'_>, owner: i64) -> Result<Bag> {
    let text = tx.inventory(owner)?;
    serde_json::from_str(&text).map_err(|error| {
        eprintln!("[auction] parsing character {owner}: {error}");
        invalid("Invalid request.")
    })
}

fn save_bag(tx: &Tx<'_>, owner: i64, revision: i64, data: &str) -> Result<()> {
    if tx.save(owner, revision, data)? {
        Ok(())
    } else {
        Err(invalid("Inventory changed. Try again."))
    }
}

struct Context<'a> {
    tx: &'a Tx<'a>,
    actor: i64,
    items: &'a ItemCatalog,
    changes: Vec<Order>,
    paid: i64,
}

impl Context<'_> {
    /// An auction is both a sale and a trade. Cancelling stays possible.
    fn allowed(&self, key: &str) -> Result<()> {
        let rules = self.items.rules(key);
        require(!rules.no_trade, "This item cannot be traded.").map_err(invalid)?;
        require(!rules.no_sell, "This item cannot be sold.").map_err(invalid)
    }

    fn create(
        &mut self,
        bag: &mut Bag,
        others: &mut IndexMap<i64, Bag>,
        src: &str,
        uid: i64,
        key: &str,
        tier: i32,
        sell: Option<bool>,
        count: i32,
        price: i32,
    ) -> Result<i32> {
        self.allowed(key)?;
        let sell = sell.ok_or_else(|| invalid("Invalid order."))?;
        require(
            price > 0 && count > 0 && count <= self.items.limit(key),
            "Invalid order.",
        )
        .map_err(invalid)?;
        let definition = self.items.definition(key, tier).map_err(invalid)?;
        let mut item = None;
        let mut order_uid = 0;
        if sell {
            let owned = bag
                .slots
                .get(src)
                .filter(|item| item.uid == uid)
                .cloned()
                .ok_or_else(|| invalid("That item moved."))?;
            require(
                numbered(src, BAG) && key == owned.key && tier == owned.tier,
                "Invalid sale.",
            )
            .map_err(invalid)?;
            take(&mut bag.slots, src, count).map_err(invalid)?;
            order_uid = if owned.count == count {
                owned.uid
            } else {
                bag.serial += 1;
                bag.serial
            };
            item = Some(owned);
        } else {
            let cost = i64::from(count) * i64::from(price);
            require(bag.gold >= cost, "Not enough gold to reserve this bid.").map_err(invalid)?;
            bag.gold -= cost;
        }
        let order = Order {
            id: 0,
            owner: self.actor,
            key: key.to_string(),
            tier: i64::from(tier),
            sell,
            count: i64::from(count),
            price: i64::from(price),
            uid: order_uid,
            definition: i64::from(definition),
            instance_id: item.as_ref().and_then(|item| item.instance_id.clone()),
            crafted_by: item.as_ref().and_then(|item| item.crafted_by.clone()),
        };
        self.place(bag, others, order, item)
    }

    fn edit(
        &mut self,
        bag: &mut Bag,
        others: &mut IndexMap<i64, Bag>,
        id: i64,
        price: i32,
        count: i32,
    ) -> Result<i32> {
        let old = self.find(id)?;
        require(
            old.owner == self.actor,
            "You can only edit your own orders.",
        )
        .map_err(invalid)?;
        self.allowed(&old.key)?;
        require(
            price > 0 && count > 0 && count <= self.items.limit(&old.key),
            "Invalid order.",
        )
        .map_err(invalid)?;
        require(
            old.count != i64::from(count) || old.price != i64::from(price),
            "Change the price or quantity.",
        )
        .map_err(invalid)?;
        let mut item = None;
        if old.sell {
            let delta = i64::from(count) - old.count;
            if delta > 0 {
                consume(bag, &old.key, old.tier as i32, delta as i32, false).map_err(invalid)?;
            } else if delta < 0 {
                let minted = bag
                    .mint(&old.key, old.tier as i32, (-delta) as i32, self.items)
                    .map_err(invalid)?;
                store_item(&mut bag.slots, minted, BAG, self.items).map_err(invalid)?;
            }
            item = Some(BagItem {
                uid: old.uid,
                key: old.key.clone(),
                tier: old.tier as i32,
                count,
                definition: old.definition as i32,
                instance_id: old.instance_id.clone(),
                crafted_by: old.crafted_by.clone(),
            });
        } else {
            let delta = i64::from(count) * i64::from(price) - old.count * old.price;
            require(bag.gold >= delta, "Not enough gold to reserve this bid.").map_err(invalid)?;
            bag.gold -= delta;
        }
        let removed = old.remaining(0);
        self.tx.update(&removed, true)?;
        self.changes.push(removed);
        let order = Order {
            id: 0,
            owner: self.actor,
            key: old.key,
            tier: old.tier,
            sell: old.sell,
            count: i64::from(count),
            price: i64::from(price),
            uid: old.uid,
            definition: old.definition,
            instance_id: old.instance_id,
            crafted_by: old.crafted_by,
        };
        self.place(bag, others, order, item)
    }

    fn cancel(&mut self, bag: &mut Bag, _others: &mut IndexMap<i64, Bag>, id: i64) -> Result<i32> {
        let order = self.find(id)?;
        require(
            order.owner == self.actor,
            "You can only cancel your own orders.",
        )
        .map_err(invalid)?;
        if order.sell {
            let item = BagItem {
                uid: order.uid,
                key: order.key.clone(),
                tier: order.tier as i32,
                count: order.count as i32,
                definition: order.definition as i32,
                instance_id: order.instance_id.clone(),
                crafted_by: order.crafted_by.clone(),
            };
            store_item(&mut bag.slots, item, BAG, self.items).map_err(invalid)?;
        } else {
            bag.gold += order.count * order.price;
        }
        let removed = order.remaining(0);
        self.tx.update(&removed, true)?;
        self.changes.push(removed);
        Ok(0)
    }

    fn fill(
        &mut self,
        bag: &mut Bag,
        others: &mut IndexMap<i64, Bag>,
        id: i64,
        count: i32,
    ) -> Result<i32> {
        let maker = self.find(id)?;
        require(
            maker.owner != self.actor && count > 0 && i64::from(count) <= maker.count,
            "Invalid fill.",
        )
        .map_err(invalid)?;
        self.allowed(&maker.key)?;
        let mut offered = None;
        if maker.sell {
            let cost = i64::from(count) * maker.price;
            require(bag.gold >= cost, "Not enough gold.").map_err(invalid)?;
            bag.gold -= cost;
        } else {
            offered =
                Some(consume(bag, &maker.key, maker.tier as i32, count, false).map_err(invalid)?);
        }
        if !self.match_order(bag, others, &maker, None, i64::from(count), offered)? {
            return Err(invalid("The buyer needs more bag space."));
        }
        Ok(0)
    }

    fn place(
        &mut self,
        bag: &mut Bag,
        others: &mut IndexMap<i64, Bag>,
        order: Order,
        item: Option<BagItem>,
    ) -> Result<i32> {
        let incoming = self.tx.create(&order)?;
        let mut left = incoming.count;
        for maker in self.tx.matches(&incoming)? {
            let n = left.min(maker.count);
            if !self.match_order(bag, others, &maker, Some(&incoming), n, item.clone())? {
                continue;
            }
            left -= n;
            if left == 0 {
                break;
            }
        }
        let updated = incoming.remaining(left);
        self.tx.update(&updated, false)?;
        self.changes.push(updated);
        if left > 0 {
            let open = self.tx.query("AND owner=? LIMIT 97", &[&self.actor])?;
            if open.len() > 96 {
                return Err(invalid("Cancel an existing order first."));
            }
        }
        Ok(left as i32)
    }

    fn match_order(
        &mut self,
        actor_bag: &mut Bag,
        others: &mut IndexMap<i64, Bag>,
        maker: &Order,
        incoming: Option<&Order>,
        n: i64,
        offered: Option<BagItem>,
    ) -> Result<bool> {
        let owner = maker.owner;
        let mut newly_loaded = if others.contains_key(&owner) {
            None
        } else {
            Some(load_bag(self.tx, owner)?)
        };
        if !maker.sell {
            let other = newly_loaded
                .as_ref()
                .or_else(|| others.get(&owner))
                .expect("owner loaded or already present");
            if !has_room(other, maker, n, self.items) {
                // Java adds the maker owner to its settlement map only after
                // a successful match. A full buyer bag must not bump that
                // owner's revision as a side effect of a skipped match.
                return Ok(false);
            }
        }
        if let Some(loaded) = newly_loaded.take() {
            others.insert(owner, loaded);
        }
        let other = others.get_mut(&owner).expect("owner was inserted above");
        if maker.sell {
            if !has_room(actor_bag, maker, n, self.items) {
                return Err(invalid("Make room in your bag."));
            }
            let uuid = maker.instance_id.clone();
            let creator = maker.crafted_by.clone();
            settle(self, maker, incoming, n, uuid, creator, actor_bag, other)?;
        } else {
            let Some(offered) = offered else {
                return Err(invalid("Missing required items."));
            };
            let uuid = offered.instance_id.clone();
            let creator = offered.crafted_by.clone();
            settle(self, maker, incoming, n, uuid, creator, other, actor_bag)?;
        }
        Ok(true)
    }

    fn find(&self, id: i64) -> Result<Order> {
        let rows = self.tx.query("AND id=?", &[&id])?;
        rows.into_iter()
            .next()
            .ok_or_else(|| invalid("That listing is no longer available."))
    }
}

#[allow(clippy::too_many_arguments)]
fn settle(
    context: &mut Context<'_>,
    maker: &Order,
    incoming: Option<&Order>,
    n: i64,
    uuid: Option<String>,
    creator: Option<String>,
    buyer: &mut Bag,
    seller: &mut Bag,
) -> Result<()> {
    if let Some(uuid) = &uuid {
        let (seller_id, buyer_id) = if maker.sell {
            (maker.owner, context.actor)
        } else {
            (context.actor, maker.owner)
        };
        context.tx.transfer(uuid, seller_id, buyer_id)?;
    }
    let delivered = buyer
        .mint(&maker.key, maker.tier as i32, n as i32, context.items)
        .map_err(invalid)?;
    let item = BagItem {
        uid: delivered.uid,
        key: delivered.key,
        tier: delivered.tier as i32,
        count: n as i32,
        definition: delivered.definition as i32,
        instance_id: uuid,
        crafted_by: creator,
    };
    store_item(&mut buyer.slots, item, BAG, context.items).map_err(invalid)?;
    let total = n * maker.price;
    seller.gold += total;
    context.paid += total;
    if let Some(incoming) = incoming
        && !incoming.sell
    {
        buyer.gold += n * (incoming.price - maker.price);
    }
    context
        .tx
        .fill(maker, incoming.map(|order| order.id), context.actor, n)?;
    let updated = maker.remaining(maker.count - n);
    context.tx.update(&updated, false)?;
    context.changes.push(updated);
    Ok(())
}

fn has_room(buyer: &Bag, order: &Order, mut n: i64, items: &ItemCatalog) -> bool {
    for index in 0..BAG {
        let Some(item) = buyer.slots.get(&index.to_string()) else {
            return true;
        };
        if item.key == order.key && i64::from(item.tier) == order.tier {
            n -= i64::from(items.limit(&order.key) - item.count);
        }
    }
    n <= 0
}
