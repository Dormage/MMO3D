//! Guild requests, the `[TAG]` in front of names, and returned items.
//!
//! The database is the only record of guilds. A session remembers its guild
//! for chat, and the tag is part of the name every other player sees.

use crate::events::session::ClientReply;
use crate::events::{Event, QuestEvent};
use crate::game::models::inventory::{BAG, Bag, Inventory, numbered, require, store_item, take};
use crate::game::models::session::Session;
use crate::game::services::{inventory, social};
use crate::ids::ConnId;
use crate::protocol::messages::chat_message::ChatMessage;
use crate::protocol::messages::guild_update::GuildUpdate;
use crate::protocol::requests::GuildRequest;
use crate::sim::state::Sim;
use crate::storage::guild::{Letter, Target};
use crate::storage::store::TradeSide;

const BANKER: i32 = 103;
/// How often absent owners are looked for: hourly.
const CHECK: u64 = 360_000;

/// The guild a session belongs to.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Badge {
    pub guild: i64,
    pub tag: String,
}

/// The name other players see.
pub(crate) fn shown_name(name: &str, badge: Option<&Badge>) -> String {
    match badge {
        Some(badge) => format!("[{}] {name}", badge.tag),
        None => name.to_string(),
    }
}

/// Read a character's guild. A failure shows them without a tag.
pub(crate) fn badge(sim: &Sim, id: i64) -> Option<Badge> {
    let place = sim.store.membership(id).unwrap_or_else(|error| {
        eprintln!("[guild] membership of character {id}: {error:#}");
        None
    })?;
    Some(Badge {
        guild: place.guild,
        tag: place.tag,
    })
}

/// Bring the session and the shown name in line with the database.
pub(crate) fn refresh(sim: &mut Sim, id: i64) {
    let badge = badge(sim, id);
    let Some(session) = sim
        .sessions
        .values_mut()
        .find(|session| session.character_id == id)
    else {
        return;
    };
    let name = shown_name(&session.character_name, badge.as_ref());
    session.guild = badge;
    if session.guild.is_none() {
        session.guild_bank = false;
    }
    if let Some(original) = &mut session.arena_original {
        original.name = name.clone();
    }
    // A ranked match keeps the names it announced.
    let fighting = session.match_id.is_some();
    if let Some(hero) = sim.heroes.get_mut(&id) {
        hero.name = name.clone();
    }
    if !fighting && let Some(actor) = sim.combat.actor_mut(id) {
        actor.name = name;
    }
    for member in social::members(sim, id) {
        social::send_roster(sim, member);
    }
}

fn send(sim: &Sim, session: &Session, message: &GuildUpdate) {
    if session.guilds && session.expires == 0 && !session.transferring {
        sim.send(session.conn, session.ack, message);
    }
}

fn send_home(sim: &Sim, id: i64) {
    let Some(session) = sim.session_for_character(id).filter(|s| s.guilds) else {
        return;
    };
    let Ok((me, home)) = sim.store.guild_home(id, sim.now_ms) else {
        return;
    };
    let online = sim
        .sessions
        .values()
        .filter(|session| session.expires == 0)
        .map(|session| session.character_id)
        .collect();
    let message = GuildUpdate::Home {
        me,
        home,
        online,
        now: sim.now_ms,
    };
    send(sim, session, &message);
}

/// Members who are online.
fn present(sim: &Sim, guild: i64) -> Vec<i64> {
    sim.sessions
        .values()
        .filter(|session| session.guild.as_ref().is_some_and(|b| b.guild == guild))
        .map(|session| session.character_id)
        .collect()
}

fn send_homes(sim: &Sim, guild: i64) {
    for id in present(sim, guild) {
        send_home(sim, id);
    }
}

/// Everyone with the guild bank open sees the change.
fn send_banks(sim: &Sim, guild: i64) {
    for id in present(sim, guild) {
        if sim
            .session_for_character(id)
            .is_some_and(|session| session.guild_bank)
        {
            send_bank(sim, id);
        }
    }
}

fn send_bank(sim: &Sim, id: i64) {
    let Some(session) = sim.session_for_character(id) else {
        return;
    };
    if let Ok((me, gold, items)) = sim.store.guild_bank(id) {
        let near = sim.world.near_service(id, BANKER);
        let message = GuildUpdate::Bank {
            me,
            gold,
            items,
            near,
        };
        send(sim, session, &message);
    }
}

fn tell(sim: &mut Sim, id: i64, text: &str) {
    social::notice(sim, id, text);
}

fn tell_guild(sim: &mut Sim, guild: i64, except: i64, text: &str) {
    for id in present(sim, guild) {
        if id != except {
            tell(sim, id, text);
        }
    }
}

fn name_of(sim: &Sim, id: i64) -> String {
    sim.session_for_character(id)
        .map(|session| session.character_name.clone())
        .or_else(|| {
            let (_, home) = sim.store.guild_home(id, sim.now_ms).ok()?;
            let member = home.members.into_iter().find(|member| member.id == id)?;
            Some(member.name)
        })
        .unwrap_or_else(|| "A player".to_string())
}

/// The bag as it may be saved with the guild bank.
fn bag(sim: &mut Sim, id: i64) -> Result<(Inventory, Bag), String> {
    let idle = sim.combat.actor(id).is_some_and(|actor| {
        !actor.dead
            && actor.hp > 0
            && actor.opponent.is_none()
            && actor.arena_match.is_none()
            && sim.tick >= actor.engaged_until
    });
    require(idle, "Finish the fight first.")?;
    require(!social::reserved(sim, id), "Finish your trade first.")?;
    inventory::copy(sim, id)
}

fn side(inventory: &Inventory, bag: &mut Bag) -> Result<TradeSide, String> {
    bag.rev = inventory.bag.rev + 1;
    let snapshot = serde_json::to_string(bag).map_err(|error| error.to_string())?;
    require(
        snapshot.encode_utf16().count() <= 60_000,
        "Inventory too large.",
    )?;
    Ok(TradeSide {
        id: inventory.id,
        revision: inventory.bag.rev,
        snapshot,
        instances: Vec::new(),
    })
}

fn keep(sim: &mut Sim, mut inventory: Inventory, bag: Bag) {
    inventory.bag = bag;
    sim.inventories.insert(inventory.id, inventory);
}

fn receive(
    bag: &mut Bag,
    item: &crate::game::models::inventory::BagItem,
    items: &crate::content::items::ItemCatalog,
) -> Result<(), String> {
    bag.serial += 1;
    let mut item = item.clone();
    item.uid = bag.serial;
    store_item(&mut bag.slots, item, BAG, items)
}

fn move_item(sim: &mut Sim, id: i64, request: &GuildRequest, deposit: bool) -> Result<(), String> {
    require(
        sim.world.near_service(id, BANKER),
        "Go to a banker to move items.",
    )?;
    let (inventory, mut bag) = bag(sim, id)?;
    let count = i32::try_from(request.amount).map_err(|_| "Invalid quantity.")?;
    let now = sim.now_ms;
    if deposit {
        let slot = &request.a;
        let known = bag
            .slots
            .get(slot)
            .is_some_and(|item| numbered(slot, BAG) && item.uid == request.id);
        require(known, "Bag changed. Try again.")?;
        let source = take(&mut bag.slots, slot, count)?;
        require(
            !sim.catalogs.items.rules(&source.key).no_trade,
            "This item cannot be traded.",
        )?;
        require(
            !sim.catalogs.items.rules(&source.key).contraband,
            "The bank does not take smuggled goods.",
        )?;
        require(
            source.instance_id.is_none() || count == source.count,
            "Invalid quantity.",
        )?;
        let item = source.quantity(count);
        let limit = sim.catalogs.items.limit(&item.key);
        let saved = side(&inventory, &mut bag)?;
        sim.store.guild_deposit(&saved, &item, limit, now)?;
    } else {
        let slot = request.a.parse().map_err(|_| "Invalid item.")?;
        let items = &sim.catalogs.items;
        sim.store
            .guild_withdraw(id, slot, request.id, count, now, |item| {
                receive(&mut bag, item, items)?;
                side(&inventory, &mut bag)
            })?;
    }
    keep(sim, inventory, bag);
    Ok(())
}

fn move_gold(sim: &mut Sim, id: i64, amount: i64) -> Result<(), String> {
    require(
        sim.world.near_service(id, BANKER),
        "Go to a banker to move gold.",
    )?;
    let (inventory, mut bag) = bag(sim, id)?;
    let gold = bag.gold.checked_sub(amount).filter(|gold| *gold >= 0);
    bag.gold = gold.ok_or("You do not carry that much gold.")?;
    let saved = side(&inventory, &mut bag)?;
    sim.store.guild_gold(&saved, amount, sim.now_ms)?;
    keep(sim, inventory, bag);
    Ok(())
}

/// Put returned items and gold into the bag, as far as there is room. Returns
/// how many are left.
fn collect(sim: &mut Sim, id: i64) -> Result<usize, String> {
    let mut waiting = sim.store.mail(id)?;
    if waiting.is_empty() {
        return Ok(0);
    }
    let (inventory, mut bag) = bag(sim, id)?;
    let mut taken: Vec<Letter> = Vec::new();
    waiting.retain(|letter| {
        let mut next = bag.clone();
        let fits = letter
            .item
            .as_ref()
            .is_none_or(|item| receive(&mut next, item, &sim.catalogs.items).is_ok());
        let Some(gold) = next.gold.checked_add(letter.gold).filter(|_| fits) else {
            return true;
        };
        next.gold = gold;
        bag = next;
        taken.push(letter.clone());
        false
    });
    require(!taken.is_empty(), "Your bag is full.")?;
    let saved = side(&inventory, &mut bag)?;
    sim.store.collect_mail(&saved, &taken, sim.now_ms)?;
    keep(sim, inventory, bag);
    Ok(waiting.len())
}

/// What one request changed.
#[derive(Default)]
struct Outcome {
    text: String,
    /// Characters whose bag changed.
    bags: Vec<i64>,
    bank: bool,
}

fn said(text: impl Into<String>) -> Result<Outcome, String> {
    Ok(Outcome {
        text: text.into(),
        ..Outcome::default()
    })
}

fn line(text: &str) -> Result<String, String> {
    let text = text.trim();
    require(
        !text
            .chars()
            .any(crate::protocol::requests::forbidden_character),
        "Use plain text on one line.",
    )?;
    Ok(text.to_string())
}

fn act(sim: &mut Sim, id: i64, request: &GuildRequest) -> Result<Outcome, String> {
    let now = sim.now_ms;
    let other = request.id;
    let guild = sim
        .session_for_character(id)
        .and_then(|session| session.guild.as_ref())
        .map(|badge| badge.guild);
    let me = name_of(sim, id);
    match request.action {
        "create" => {
            let name = line(&request.a)?;
            let tag = request.b.trim().to_uppercase();
            sim.store.create_guild(id, &name, &tag, now)?;
            refresh(sim, id);
            said(format!("{name} [{tag}] is founded."))
        }
        "invite" => {
            let name = request.a.trim().to_string();
            let target = if name.is_empty() {
                Target::Id(other)
            } else {
                Target::Name(&name)
            };
            let (target, name) = sim.store.guild_invite(id, target, now)?;
            tell(
                sim,
                target,
                &format!("{me} invites you to a guild. Open the Guild window to answer."),
            );
            send_home(sim, target);
            said(format!("{name} is invited. They can answer within 7 days."))
        }
        "cancel_invite" => {
            sim.store.cancel_guild_invite(id, other)?;
            send_home(sim, other);
            said("Invitation cancelled.")
        }
        "accept" | "decline" => {
            let accept = request.action == "accept";
            sim.store.answer_guild_invite(id, other, accept, now)?;
            if accept {
                refresh(sim, id);
                tell_guild(sim, other, id, &format!("{me} joined the guild."));
                return said("Welcome to the guild.");
            }
            send_homes(sim, other);
            said("Invitation declined.")
        }
        "apply" | "withdraw_application" => {
            let apply = request.action == "apply";
            sim.store.guild_apply(id, other, apply, now)?;
            send_homes(sim, other);
            said(if apply {
                "Application sent. The guild can answer within 7 days."
            } else {
                "Application withdrawn."
            })
        }
        "admit" | "reject" => {
            let accept = request.action == "admit";
            sim.store.answer_guild_application(id, other, accept, now)?;
            let name = name_of(sim, other);
            if accept {
                refresh(sim, other);
                if let Some(guild) = guild {
                    tell_guild(sim, guild, other, &format!("{name} joined the guild."));
                }
                tell(sim, other, "Your guild application was accepted.");
            } else {
                tell(sim, other, "Your guild application was declined.");
            }
            send_home(sim, other);
            said(if accept { "Accepted." } else { "Declined." })
        }
        "kick" => {
            let name = name_of(sim, other);
            sim.store.guild_kick(id, other)?;
            refresh(sim, other);
            tell(sim, other, "You were removed from the guild.");
            send_home(sim, other);
            said(format!("{name} was removed."))
        }
        "leave" => {
            sim.store.guild_leave(id)?;
            refresh(sim, id);
            if let Some(guild) = guild {
                tell_guild(sim, guild, id, &format!("{me} left the guild."));
            }
            said("You left the guild.")
        }
        "promote" | "demote" => {
            let promote = request.action == "promote";
            sim.store.guild_promote(id, other, promote)?;
            let name = name_of(sim, other);
            tell(
                sim,
                other,
                if promote {
                    "You are now a guild manager."
                } else {
                    "You are no longer a guild manager."
                },
            );
            said(if promote {
                format!("{name} is now a manager.")
            } else {
                format!("{name} is no longer a manager.")
            })
        }
        "transfer" => {
            sim.store.guild_transfer(id, other)?;
            let name = name_of(sim, other);
            tell(sim, other, "You now own the guild.");
            said(format!("{name} now owns the guild."))
        }
        "permissions" => {
            sim.store.guild_permissions(
                id,
                other,
                request.amount & 1 != 0,
                request.amount & 2 != 0,
            )?;
            Ok(Outcome {
                text: "Bank access changed.".to_string(),
                bank: true,
                ..Outcome::default()
            })
        }
        "motd" => {
            sim.store.guild_motd(id, &line(&request.a)?)?;
            said("Message of the day saved.")
        }
        "rename" => {
            let name = line(&request.a)?;
            let tag = request.b.trim().to_uppercase();
            sim.store.guild_rename(id, &name, &tag, now)?;
            if let Some(guild) = guild {
                for member in present(sim, guild) {
                    refresh(sim, member);
                }
            }
            said(format!("The guild is now {name} [{tag}]."))
        }
        "disband" => {
            let members = sim.store.guild_disband(id, now)?;
            let mut bags = Vec::new();
            for member in members {
                refresh(sim, member);
                if member != id {
                    tell(sim, member, "Your guild was disbanded.");
                }
                let before = sim.inventories.get(&member).map(|value| value.revision());
                if before.is_none() {
                    continue;
                }
                // What does not fit, or arrives during a fight, waits.
                let rest = collect(sim, member).unwrap_or(1);
                if sim.inventories.get(&member).map(|value| value.revision()) != before {
                    bags.push(member);
                    tell(sim, member, "Your share of the guild bank is in your bag.");
                }
                if rest > 0 {
                    tell(
                        sim,
                        member,
                        "Things from the guild bank wait for you in the Guild window.",
                    );
                }
                send_home(sim, member);
            }
            Ok(Outcome {
                text: "The guild is disbanded.".to_string(),
                bags,
                bank: false,
            })
        }
        "deposit_item" | "withdraw_item" => {
            let deposit = request.action == "deposit_item";
            move_item(sim, id, request, deposit)?;
            Ok(Outcome {
                text: if deposit { "Deposited." } else { "Taken." }.to_string(),
                bags: vec![id],
                bank: true,
            })
        }
        "deposit_gold" | "withdraw_gold" => {
            require(request.amount > 0, "Enter an amount of gold.")?;
            let deposit = request.action == "deposit_gold";
            move_gold(
                sim,
                id,
                if deposit {
                    request.amount
                } else {
                    -request.amount
                },
            )?;
            Ok(Outcome {
                text: format!(
                    "{} {} gold.",
                    if deposit { "Deposited" } else { "Took" },
                    request.amount
                ),
                bags: vec![id],
                bank: true,
            })
        }
        "lock" => {
            let slot = request.a.parse().map_err(|_| "Invalid item.")?;
            let locked = request.amount != 0;
            sim.store.guild_lock(id, slot, other, locked)?;
            Ok(Outcome {
                text: if locked {
                    "Locked. Ordinary members cannot take it."
                } else {
                    "Unlocked."
                }
                .to_string(),
                bank: true,
                ..Outcome::default()
            })
        }
        "collect" => {
            let left = collect(sim, id)?;
            Ok(Outcome {
                text: if left == 0 {
                    "Everything is in your bag.".to_string()
                } else {
                    format!("Your bag is full. {left} left.")
                },
                bags: vec![id],
                bank: false,
            })
        }
        _ => Err("Unknown guild action.".to_string()),
    }
}

/// Handle one `GUILD_REQUEST`.
pub(crate) fn request(sim: &mut Sim, reply: ClientReply, request: &GuildRequest) -> Vec<Event> {
    let Some(session) = sim.sessions.get_mut(&reply.conn) else {
        return Vec::new();
    };
    let id = session.character_id;
    let first = !session.guilds;
    session.guilds = true;
    let before = session.guild.as_ref().map(|badge| badge.guild);
    let answer = |sim: &Sim, result: Result<GuildUpdate, String>| {
        let message = result.unwrap_or_else(|text| GuildUpdate::Notice { ok: false, text });
        if let Some(session) = sim.sessions.get(&reply.conn) {
            send(sim, session, &message);
        }
        Vec::new()
    };
    match request.action {
        "home" => {
            send_home(sim, id);
            if first {
                greet(sim, id);
            }
            return Vec::new();
        }
        "directory" => {
            let rows = sim.store.guild_directory(id, request.a.trim());
            return answer(sim, rows.map(GuildUpdate::Directory));
        }
        "log" => {
            let rows = sim.store.guild_log(id);
            return answer(sim, rows.map(GuildUpdate::Log));
        }
        "bank" | "bank_close" => {
            if let Some(session) = sim.sessions.get_mut(&reply.conn) {
                session.guild_bank = request.action == "bank" && session.guild.is_some();
            }
            if request.action == "bank" {
                send_bank(sim, id);
            }
            return Vec::new();
        }
        _ => {}
    }
    let outcome = match act(sim, id, request) {
        Ok(outcome) => outcome,
        Err(text) => {
            // The window may show something that has changed since.
            send_home(sim, id);
            if sim
                .sessions
                .get(&reply.conn)
                .is_some_and(|session| session.guild_bank)
            {
                send_bank(sim, id);
            }
            return answer(sim, Err(text));
        }
    };
    let after = sim
        .sessions
        .get(&reply.conn)
        .and_then(|session| session.guild.as_ref())
        .map(|badge| badge.guild);
    if outcome.bank && request.action != "permissions" {
        if let Some(guild) = after {
            send_banks(sim, guild);
        }
    } else {
        if let Some(guild) = before {
            send_homes(sim, guild);
            if outcome.bank {
                send_banks(sim, guild);
            }
        }
        if after != before {
            if let Some(guild) = after {
                send_homes(sim, guild);
            }
        }
        if after.is_none() {
            send_home(sim, id);
        }
    }
    answer(
        sim,
        Ok(GuildUpdate::Notice {
            ok: true,
            text: outcome.text,
        }),
    );
    outcome
        .bags
        .into_iter()
        .map(|id| Event::Quest(QuestEvent::TouchInventory { id }))
        .collect()
}

/// Say once per visit what waits in the guild window.
fn greet(sim: &mut Sim, id: i64) {
    let Ok((me, home)) = sim.store.guild_home(id, sim.now_ms) else {
        return;
    };
    match &me {
        Some(place) if !home.motd.is_empty() => {
            if let Some(session) = sim.session_for_character(id) {
                // A senderless guild announcement, private to the joining member.
                let message = ChatMessage::Player {
                    channel: "guild".into(),
                    sender: String::new(),
                    id: 0,
                    recipient: String::new(),
                    text: format!("{}: {}", place.name, home.motd),
                };
                sim.send(session.conn, session.ack, &message);
            }
        }
        None if !home.invites.is_empty() => {
            tell(
                sim,
                id,
                "A guild invites you. Open the Guild window to answer.",
            );
        }
        _ => {}
    }
    if me.is_some_and(|place| place.manages()) && !home.applications.is_empty() {
        tell(sim, id, "Someone applied to join your guild.");
    }
    if home.mail > 0 {
        tell(
            sim,
            id,
            "Things from a guild bank wait for you in the Guild window.",
        );
    }
}

/// Remember when a character was last here. The others see them come and go.
pub(crate) fn seen(sim: &Sim, id: i64) {
    if let Err(error) = sim.store.saw_characters(&[id], sim.now_ms) {
        eprintln!("[guild] saving the last visit of character {id}: {error:#}");
    }
}

/// The guild of someone who just came or left.
pub(crate) fn announce(sim: &Sim, badge: Option<&Badge>) {
    if let Some(badge) = badge {
        send_homes(sim, badge.guild);
    }
}

pub(crate) fn tick(sim: &mut Sim, tick: u64) {
    if tick % CHECK != 1_000 {
        return;
    }
    let online: Vec<i64> = sim.sessions.values().map(|s| s.character_id).collect();
    if let Err(error) = sim.store.saw_characters(&online, sim.now_ms) {
        eprintln!("[guild] saving who is online: {error:#}");
        return;
    }
    for guild in sim.store.guild_succession(sim.now_ms).unwrap_or_default() {
        tell_guild(
            sim,
            guild,
            0,
            "The guild has a new owner, because the last one was away for 14 days.",
        );
        send_homes(sim, guild);
    }
}

#[cfg(test)]
mod tests {
    use tokio::sync::mpsc::UnboundedReceiver;

    use super::*;
    use crate::game::models::position::WorldPosition;
    use crate::game::services::social::tests::{Fixture, drain, fixture, player};
    use crate::protocol::MessageType;
    use crate::protocol::net::Outbound;
    use crate::protocol::requests;

    fn ask(
        fixture: &mut Fixture,
        id: i64,
        action: &str,
        target: i64,
        amount: i64,
        a: &str,
        b: &str,
    ) {
        let body = requests::encode::guild(action, target, amount, a, b);
        let parsed = requests::guild(&body).unwrap();
        assert_eq!(parsed.action, action);
        let reply = ClientReply {
            conn: ConnId(10 + id as u64),
            sequence: 1,
        };
        request(&mut fixture.sim, reply, &parsed);
    }

    /// The text of the last answer inside the window.
    fn answer(input: &mut UnboundedReceiver<Outbound>) -> (bool, String) {
        let packet = drain(input)
            .into_iter()
            .filter(|p| p.message_type == MessageType::GuildUpdate && p.payload[0] == 4)
            .next_back()
            .expect("an answer");
        let text = String::from_utf8(packet.payload[4..].to_vec()).unwrap();
        (packet.payload[1] == 1, text)
    }

    fn at_banker(sim: &mut Sim, id: i64) {
        sim.world.spawn(id, "town");
        let target = sim
            .world
            .npcs("town")
            .and_then(|layout| layout.service(BANKER))
            .expect("a banker");
        let map = sim.world.map("town").unwrap();
        let point = map.point(map.nearest(target, 2100, 750));
        sim.world
            .move_to(id, WorldPosition::new(point.x, point.y), 0);
        for tick in 1..60_000 {
            if !sim.world.snapshot(id).unwrap().moving {
                break;
            }
            sim.world.advance(id, tick);
        }
        assert!(sim.world.near_service(id, BANKER));
    }

    #[test]
    fn founding_joining_and_disbanding_change_the_shown_names_and_bags() {
        let mut fixture = fixture();
        fixture.sim.now_ms = 1_800_000_000_000;
        let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR"));
        fixture
            .sim
            .world
            .enable_npcs_with_defaults(
                "town",
                &root.join("tests/world-edits"),
                &root.join("../data"),
                &root.join("data"),
            )
            .unwrap();
        let mut bag = Bag {
            gold: 100,
            ..Bag::default()
        };
        let ore = bag.mint("ore", 1, 30, &fixture.sim.catalogs.items).unwrap();
        bag.slots.insert("0".to_string(), ore);
        let mut a = player(&mut fixture, 11, 1, "Alpha", bag);
        let mut b = player(&mut fixture, 12, 2, "Beta", Bag::default());
        ask(&mut fixture, 2, "home", 0, 0, "", "");
        ask(&mut fixture, 1, "create", 0, 0, "First Light", "fl");
        assert_eq!(
            answer(&mut a),
            (true, "First Light [FL] is founded.".into())
        );
        let shown = |f: &Fixture, id| f.sim.combat.actor(id).unwrap().name.clone();
        assert_eq!(shown(&fixture, 1), "[FL] Alpha");
        ask(&mut fixture, 1, "invite", 0, 0, "beta", "");
        assert!(answer(&mut a).0);
        assert!(
            drain(&mut b)
                .iter()
                .any(|packet| packet.message_type == MessageType::GuildUpdate)
        );
        let guild = fixture.sim.store.membership(1).unwrap().unwrap().guild;
        ask(&mut fixture, 2, "accept", guild, 0, "", "");
        assert!(answer(&mut b).0);
        assert_eq!(shown(&fixture, 2), "[FL] Beta");

        // Items and gold only move beside the banker.
        ask(&mut fixture, 1, "deposit_item", 1, 10, "0", "");
        assert!(answer(&mut a).1.contains("banker"));
        at_banker(&mut fixture.sim, 1);
        ask(&mut fixture, 1, "deposit_item", 1, 10, "0", "");
        assert_eq!(answer(&mut a), (true, "Deposited.".into()));
        ask(&mut fixture, 1, "deposit_item", 1, 21, "0", "");
        assert!(!answer(&mut a).0);
        let slots = &mut fixture.sim.inventories.get_mut(&1).unwrap().bag.slots;
        let mut relic = slots["0"].quantity(1);
        (relic.key, relic.uid) = ("venom_extractor".to_string(), 77);
        slots.insert("9".to_string(), relic);
        ask(&mut fixture, 1, "deposit_item", 77, 1, "9", "");
        assert!(answer(&mut a).1.contains("cannot be traded"));
        let slots = &mut fixture.sim.inventories.get_mut(&1).unwrap().bag.slots;
        slots.shift_remove("9");
        ask(&mut fixture, 1, "deposit_gold", 0, 60, "", "");
        ask(&mut fixture, 1, "deposit_gold", 0, 60, "", "");
        assert!(answer(&mut a).1.contains("that much gold"));
        assert_eq!(fixture.sim.inventories[&1].bag.gold, 40);
        assert_eq!(fixture.sim.inventories[&1].bag.slots["0"].count, 20);

        // Nothing leaves a bag during a fight.
        fixture.sim.combat.actor_mut(1).unwrap().engaged_until = 100;
        ask(&mut fixture, 1, "withdraw_gold", 0, 10, "", "");
        assert!(answer(&mut a).1.contains("fight"));
        fixture.sim.combat.actor_mut(1).unwrap().engaged_until = 0;

        ask(&mut fixture, 1, "disband", 0, 0, "", "");
        assert_eq!(shown(&fixture, 1), "Alpha");
        assert_eq!(shown(&fixture, 2), "Beta");
        let bags = &fixture.sim.inventories;
        assert_eq!((bags[&1].bag.gold, bags[&2].bag.gold), (70, 30));
        assert_eq!(bags[&1].bag.slots["0"].count, 30);
        assert!(fixture.sim.store.mail(1).unwrap().is_empty());
    }
}
