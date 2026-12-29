//! Guilds: members, invitations, applications, the shared bank and its log.
//!
//! Every operation is one write transaction, so limits hold no matter how many
//! requests arrive at once. A refusal is a sentence for the player.

use rusqlite::{Connection, OptionalExtension, Row, TransactionBehavior, params};

use crate::game::models::inventory::BagItem;
use crate::storage::store::{TradeSide, save_inventory_tx};
use crate::storage::{Store, item_history};

pub const MEMBERS: i64 = 50;
pub const SLOTS: i64 = 200;
const INVITES: i64 = 20;
const APPLICATIONS: i64 = 50;
const APPLICATIONS_EACH: i64 = 5;
const DAY: i64 = 24 * 3_600_000;
/// Invitations and applications lapse after a week.
const PENDING_LIFE: i64 = 7 * DAY;
pub const RENAME_WAIT: i64 = 7 * DAY;
const INVITE_WAIT: i64 = 10_000;
/// An owner who stays away this long hands the guild to someone active.
const OWNER_AWAY: i64 = 14 * DAY;
const LOG_ROWS: i64 = 300;
const DIRECTORY_ROWS: i64 = 60;

pub const MEMBER: u8 = 0;
pub const MANAGER: u8 = 1;
pub const OWNER: u8 = 2;

pub(super) const SCHEMA: &str = "
CREATE TABLE IF NOT EXISTS guilds(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
  tag TEXT NOT NULL UNIQUE COLLATE NOCASE, motd TEXT NOT NULL DEFAULT '',
  gold INTEGER NOT NULL DEFAULT 0 CHECK(gold>=0), serial INTEGER NOT NULL DEFAULT 0,
  created_ms INTEGER NOT NULL, renamed_ms INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS guild_members(
  character_id INTEGER PRIMARY KEY REFERENCES characters(id),
  guild_id INTEGER NOT NULL REFERENCES guilds(id),
  role INTEGER NOT NULL DEFAULT 0 CHECK(role BETWEEN 0 AND 2),
  can_deposit INTEGER NOT NULL DEFAULT 1, can_withdraw INTEGER NOT NULL DEFAULT 0,
  joined_ms INTEGER NOT NULL, invited_ms INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS guild_roster ON guild_members(guild_id);
CREATE UNIQUE INDEX IF NOT EXISTS guild_owner ON guild_members(guild_id) WHERE role=2;
CREATE TABLE IF NOT EXISTS guild_invites(
  guild_id INTEGER NOT NULL REFERENCES guilds(id),
  character_id INTEGER NOT NULL REFERENCES characters(id),
  inviter INTEGER NOT NULL REFERENCES characters(id), at_ms INTEGER NOT NULL,
  PRIMARY KEY(guild_id,character_id)
);
CREATE TABLE IF NOT EXISTS guild_applications(
  guild_id INTEGER NOT NULL REFERENCES guilds(id),
  character_id INTEGER NOT NULL REFERENCES characters(id), at_ms INTEGER NOT NULL,
  PRIMARY KEY(guild_id,character_id)
);
CREATE TABLE IF NOT EXISTS guild_items(
  guild_id INTEGER NOT NULL REFERENCES guilds(id), slot INTEGER NOT NULL,
  item TEXT NOT NULL, depositor INTEGER NOT NULL REFERENCES characters(id),
  locked INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(guild_id,slot)
);
CREATE TABLE IF NOT EXISTS guild_log(
  id INTEGER PRIMARY KEY, guild_id INTEGER NOT NULL, character_id INTEGER NOT NULL,
  name TEXT NOT NULL, deposit INTEGER NOT NULL, item_key TEXT, tier INTEGER NOT NULL,
  amount INTEGER NOT NULL, at_ms INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS guild_history ON guild_log(guild_id,id);
CREATE TABLE IF NOT EXISTS mail(
  id INTEGER PRIMARY KEY, character_id INTEGER NOT NULL REFERENCES characters(id),
  sender TEXT NOT NULL, item TEXT, gold INTEGER NOT NULL DEFAULT 0, at_ms INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS mail_box ON mail(character_id);
CREATE TABLE IF NOT EXISTS character_seen(
  character_id INTEGER PRIMARY KEY REFERENCES characters(id), at_ms INTEGER NOT NULL
);
";

/// Why an operation wrote nothing.
#[derive(Debug)]
pub enum Refusal {
    Player(String),
    Broken(anyhow::Error),
}

impl From<&str> for Refusal {
    fn from(text: &str) -> Self {
        Self::Player(text.to_string())
    }
}

impl From<String> for Refusal {
    fn from(text: String) -> Self {
        Self::Player(text)
    }
}

impl From<rusqlite::Error> for Refusal {
    fn from(error: rusqlite::Error) -> Self {
        Self::Broken(error.into())
    }
}

impl From<serde_json::Error> for Refusal {
    fn from(error: serde_json::Error) -> Self {
        Self::Broken(error.into())
    }
}

impl From<anyhow::Error> for Refusal {
    fn from(error: anyhow::Error) -> Self {
        Self::Broken(error)
    }
}

type Work<T> = Result<T, Refusal>;

fn need(valid: bool, text: &str) -> Work<()> {
    if valid { Ok(()) } else { Err(text.into()) }
}

/// One character's place in a guild.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Membership {
    pub guild: i64,
    pub name: String,
    pub tag: String,
    pub role: u8,
    pub deposit: bool,
    pub withdraw: bool,
}

impl Membership {
    pub fn manages(&self) -> bool {
        self.role >= MANAGER
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Member {
    pub id: i64,
    pub name: String,
    pub role: u8,
    pub deposit: bool,
    pub withdraw: bool,
    /// Tier of the main weapon, or zero without one.
    pub tier: i64,
    pub seen: i64,
    pub joined: i64,
}

/// An invitation or application, from the side that is not looking.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Pending {
    pub id: i64,
    pub name: String,
    pub note: String,
    pub until: i64,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Card {
    pub id: i64,
    pub name: String,
    pub tag: String,
    pub members: i64,
    pub applied: bool,
}

#[derive(Debug, Clone, Default)]
pub struct Home {
    pub motd: String,
    pub rename_at: i64,
    pub members: Vec<Member>,
    /// Sent by the guild. For someone without a guild: received.
    pub invites: Vec<Pending>,
    pub applications: Vec<Pending>,
    /// Items and gold waiting to be collected.
    pub mail: i64,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Stored {
    pub slot: i64,
    pub item: BagItem,
    pub depositor: i64,
    pub owner: String,
    pub locked: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LogRow {
    pub name: String,
    pub deposit: bool,
    /// Gold has no key.
    pub key: String,
    pub tier: i64,
    pub amount: i64,
    pub at: i64,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Letter {
    pub id: i64,
    pub item: Option<BagItem>,
    pub gold: i64,
}

/// Who is meant by an invitation.
pub enum Target<'a> {
    Id(i64),
    Name(&'a str),
}

const RESERVED: [&str; 14] = [
    "GM", "GMS", "ADM", "ADMN", "MOD", "MODS", "DEV", "DEVS", "NPC", "SYS", "BOT", "BOTS", "HELP",
    "NULL",
];
const RESERVED_NAMES: [&str; 8] = [
    "admin",
    "moderator",
    "gamemaster",
    "developer",
    "system",
    "support",
    "official",
    "mmobpg",
];
const RUDE_TAGS: [&str; 23] = [
    "FUCK", "FUK", "FCK", "FUC", "SHIT", "SHT", "CUNT", "CNT", "NIGG", "NIGA", "NIG", "NGR", "FAG",
    "FAGS", "KKK", "NAZI", "SS", "88", "1488", "RAPE", "SLUT", "KYS", "HTLR",
];
const RUDE_NAMES: [&str; 16] = [
    "fuck",
    "shit",
    "cunt",
    "nigg",
    "faggot",
    "nazi",
    "hitler",
    "rapist",
    "raping",
    "whore",
    "slut",
    "holocaust",
    "retard",
    "pedo",
    "1488",
    "kkk",
];

fn valid_tag(tag: &str) -> Work<()> {
    need(
        (1..=4).contains(&tag.len())
            && tag
                .bytes()
                .all(|byte| byte.is_ascii_uppercase() || byte.is_ascii_digit()),
        "A tag has 1 to 4 letters A-Z or digits.",
    )?;
    need(
        !RESERVED.contains(&tag) && !RUDE_TAGS.contains(&tag),
        "This tag is not allowed.",
    )
}

fn valid_guild(name: &str) -> Work<()> {
    need(
        (3..=24).contains(&name.len())
            && name
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || byte == b' ')
            && !name.starts_with(' ')
            && !name.ends_with(' ')
            && !name.contains("  "),
        "A guild name has 3 to 24 letters, digits or single spaces.",
    )?;
    let plain = name.to_ascii_lowercase().replace(' ', "");
    need(
        !RUDE_NAMES.iter().any(|word| plain.contains(word))
            && !RESERVED_NAMES.iter().any(|word| plain.contains(word)),
        "This name is not allowed.",
    )
}

/// Names and tags are free when no other guild uses them, whatever the case.
fn unused(tx: &Connection, guild: i64, name: &str, tag: &str) -> Work<()> {
    let taken = |column: &str, value: &str| -> rusqlite::Result<bool> {
        tx.query_row(
            &format!("SELECT EXISTS(SELECT 1 FROM guilds WHERE {column}=?1 AND id<>?2)"),
            params![value, guild],
            |row| row.get(0),
        )
    };
    need(!taken("name", name)?, "Another guild has this name.")?;
    need(!taken("tag", tag)?, "Another guild has this tag.")
}

fn membership(tx: &Connection, id: i64) -> rusqlite::Result<Option<Membership>> {
    tx.query_row(
        "SELECT g.id,g.name,g.tag,m.role,m.can_deposit,m.can_withdraw FROM guild_members m
         JOIN guilds g ON g.id=m.guild_id WHERE m.character_id=?1",
        [id],
        |row| {
            let role = row.get(3)?;
            Ok(Membership {
                guild: row.get(0)?,
                name: row.get(1)?,
                tag: row.get(2)?,
                role,
                deposit: role == OWNER || row.get(4)?,
                withdraw: role == OWNER || row.get(5)?,
            })
        },
    )
    .optional()
}

fn mine(tx: &Connection, id: i64) -> Work<Membership> {
    membership(tx, id)?.ok_or_else(|| "You are not in a guild.".into())
}

fn manager(tx: &Connection, id: i64) -> Work<Membership> {
    let me = mine(tx, id)?;
    need(me.manages(), "Only the owner and managers can do this.")?;
    Ok(me)
}

fn owner(tx: &Connection, id: i64) -> Work<Membership> {
    let me = mine(tx, id)?;
    need(me.role == OWNER, "Only the owner can do this.")?;
    Ok(me)
}

/// Another member of the same guild.
fn fellow(tx: &Connection, me: &Membership, id: i64, target: i64) -> Work<Membership> {
    let other = membership(tx, target)?.filter(|other| other.guild == me.guild && target != id);
    other.ok_or_else(|| "This player is not in your guild.".into())
}

fn hero_name(tx: &Connection, id: i64) -> rusqlite::Result<String> {
    tx.query_row("SELECT name FROM characters WHERE id=?1", [id], |row| {
        row.get(0)
    })
}

/// Lapsed invitations and applications do not count and cannot be answered.
fn sweep(tx: &Connection, now: i64) -> rusqlite::Result<()> {
    for table in ["guild_invites", "guild_applications"] {
        tx.execute(
            &format!("DELETE FROM {table} WHERE at_ms<=?1"),
            [now - PENDING_LIFE],
        )?;
    }
    Ok(())
}

fn count(tx: &Connection, table: &str, column: &str, id: i64) -> rusqlite::Result<i64> {
    tx.query_row(
        &format!("SELECT count(*) FROM {table} WHERE {column}=?1"),
        [id],
        |row| row.get(0),
    )
}

/// The only way into an existing guild. The caller's transaction already holds
/// the write lock, so the limit cannot be passed by several at once.
fn join(tx: &Connection, guild: i64, id: i64, now: i64) -> Work<()> {
    need(
        membership(tx, id)?.is_none(),
        "Already in a guild. Leave it first.",
    )?;
    need(
        count(tx, "guild_members", "guild_id", guild)? < MEMBERS,
        "This guild is full.",
    )?;
    tx.execute(
        "INSERT INTO guild_members(character_id,guild_id,joined_ms) VALUES(?1,?2,?3)",
        params![id, guild, now],
    )?;
    tx.execute(
        "DELETE FROM guild_invites WHERE guild_id=?1 AND character_id=?2",
        [guild, id],
    )?;
    tx.execute("DELETE FROM guild_applications WHERE character_id=?1", [id])?;
    Ok(())
}

fn record(
    tx: &Connection,
    guild: i64,
    id: i64,
    deposit: bool,
    item: Option<&BagItem>,
    amount: i64,
    now: i64,
) -> Work<()> {
    tx.execute(
        "INSERT INTO guild_log(guild_id,character_id,name,deposit,item_key,tier,amount,at_ms)
         VALUES(?1,?2,?3,?4,?5,?6,?7,?8)",
        params![
            guild,
            id,
            hero_name(tx, id)?,
            deposit,
            item.map(|item| &item.key),
            item.map_or(0, |item| item.tier),
            amount,
            now
        ],
    )?;
    Ok(())
}

fn save_bag(tx: &Connection, side: &TradeSide) -> Work<()> {
    need(
        save_inventory_tx(tx, side.id, side.revision, &side.snapshot, "guild_bank")?,
        "Bag changed. Try again.",
    )
}

fn stored(tx: &Connection, guild: i64) -> Work<Vec<Stored>> {
    let mut statement = tx.prepare(
        "SELECT i.slot,i.item,i.depositor,c.name,i.locked FROM guild_items i
         JOIN characters c ON c.id=i.depositor WHERE i.guild_id=?1 ORDER BY i.slot",
    )?;
    let rows = statement.query_map([guild], |row| {
        let text: String = row.get(1)?;
        Ok((row.get(0)?, text, row.get(2)?, row.get(3)?, row.get(4)?))
    })?;
    let mut items = Vec::new();
    for row in rows {
        let (slot, text, depositor, owner, locked) = row?;
        items.push(Stored {
            slot,
            item: serde_json::from_str(&text)?,
            depositor,
            owner,
            locked,
        });
    }
    Ok(items)
}

fn put(tx: &Connection, guild: i64, row: &Stored) -> Work<()> {
    tx.execute(
        "INSERT OR REPLACE INTO guild_items(guild_id,slot,item,depositor,locked)
         VALUES(?1,?2,?3,?4,?5)",
        params![
            guild,
            row.slot,
            serde_json::to_string(&row.item)?,
            row.depositor,
            row.locked
        ],
    )?;
    Ok(())
}

fn pending(row: &Row<'_>) -> rusqlite::Result<Pending> {
    Ok(Pending {
        id: row.get(0)?,
        name: row.get(1)?,
        note: row.get(2)?,
        until: row.get::<_, i64>(3)? + PENDING_LIFE,
    })
}

impl Store {
    /// Run one guild operation. A refusal or failure writes nothing.
    fn guild<T>(&self, work: impl FnOnce(&Connection) -> Work<T>) -> Result<T, String> {
        let run = || -> Work<T> {
            let mut connection = self.connect()?;
            let tx = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
            let value = work(&tx)?;
            tx.commit()?;
            Ok(value)
        };
        run().map_err(|refusal| match refusal {
            Refusal::Player(text) => text,
            Refusal::Broken(error) => {
                eprintln!("[guild] {error:#}");
                "Guilds are unavailable. Try again.".to_string()
            }
        })
    }

    pub fn membership(&self, id: i64) -> anyhow::Result<Option<Membership>> {
        Ok(membership(&*self.connect()?, id)?)
    }

    /// Everyone in the guild.
    pub fn guild_members(&self, guild: i64) -> anyhow::Result<Vec<i64>> {
        let connection = self.connect()?;
        let mut statement =
            connection.prepare("SELECT character_id FROM guild_members WHERE guild_id=?1")?;
        let rows = statement.query_map([guild], |row| row.get(0))?;
        Ok(rows.collect::<rusqlite::Result<_>>()?)
    }

    pub fn saw_characters(&self, ids: &[i64], now: i64) -> anyhow::Result<()> {
        let mut connection = self.connect()?;
        let tx = connection.transaction()?;
        for id in ids {
            tx.execute(
                "INSERT OR REPLACE INTO character_seen(character_id,at_ms) VALUES(?1,?2)",
                [*id, now],
            )?;
        }
        Ok(tx.commit()?)
    }

    pub fn create_guild(&self, id: i64, name: &str, tag: &str, now: i64) -> Result<i64, String> {
        self.guild(|tx| {
            valid_guild(name)?;
            valid_tag(tag)?;
            need(
                membership(tx, id)?.is_none(),
                "Already in a guild. Leave it first.",
            )?;
            unused(tx, 0, name, tag)?;
            tx.execute(
                "INSERT INTO guilds(name,tag,created_ms) VALUES(?1,?2,?3)",
                params![name, tag, now],
            )?;
            let guild = tx.last_insert_rowid();
            tx.execute(
                "INSERT INTO guild_members(character_id,guild_id,role,can_withdraw,joined_ms)
                 VALUES(?1,?2,2,1,?3)",
                [id, guild, now],
            )?;
            tx.execute("DELETE FROM guild_applications WHERE character_id=?1", [id])?;
            Ok(guild)
        })
    }

    /// Invite a character, online or not. Returns who was invited.
    pub fn guild_invite(
        &self,
        id: i64,
        target: Target<'_>,
        now: i64,
    ) -> Result<(i64, String), String> {
        self.guild(|tx| {
            sweep(tx, now)?;
            let me = manager(tx, id)?;
            let (query, name) = match target {
                Target::Id(id) => ("SELECT id,name FROM characters WHERE id=?1", id.to_string()),
                Target::Name(name) => (
                    "SELECT id,name FROM characters WHERE name=?1 LIMIT 2",
                    name.to_string(),
                ),
            };
            let found: Vec<(i64, String)> = tx
                .prepare(query)?
                .query_map([name], |row| Ok((row.get(0)?, row.get(1)?)))?
                .collect::<rusqlite::Result<_>>()?;
            let [(target, name)] = &found[..] else {
                return Err(if found.is_empty() {
                    "No character has this name."
                } else {
                    "Several characters have this name. Click the player instead."
                }
                .into());
            };
            let theirs = membership(tx, *target)?;
            need(
                theirs.is_none_or(|other| other.guild != me.guild),
                "Already in your guild.",
            )?;
            let known = |table: &str| -> rusqlite::Result<bool> {
                tx.query_row(
                    &format!(
                        "SELECT EXISTS(SELECT 1 FROM {table} WHERE guild_id=?1 AND character_id=?2)"
                    ),
                    [me.guild, *target],
                    |row| row.get(0),
                )
            };
            need(!known("guild_invites")?, "Already invited.")?;
            need(
                !known("guild_applications")?,
                "They already applied. Accept the application instead.",
            )?;
            need(
                count(tx, "guild_invites", "guild_id", me.guild)? < INVITES,
                "Too many open invitations. Cancel one first.",
            )?;
            let last: i64 = tx.query_row(
                "SELECT invited_ms FROM guild_members WHERE character_id=?1",
                [id],
                |row| row.get(0),
            )?;
            let wait = last + INVITE_WAIT - now;
            if wait > 0 {
                return Err(format!("Wait {}s before inviting again.", (wait + 999) / 1000).into());
            }
            tx.execute(
                "INSERT INTO guild_invites(guild_id,character_id,inviter,at_ms) VALUES(?1,?2,?3,?4)",
                [me.guild, *target, id, now],
            )?;
            tx.execute(
                "UPDATE guild_members SET invited_ms=?1 WHERE character_id=?2",
                [now, id],
            )?;
            Ok((*target, name.clone()))
        })
    }

    pub fn cancel_guild_invite(&self, id: i64, target: i64) -> Result<(), String> {
        self.guild(|tx| {
            let me = manager(tx, id)?;
            let gone = tx.execute(
                "DELETE FROM guild_invites WHERE guild_id=?1 AND character_id=?2",
                [me.guild, target],
            )?;
            need(gone == 1, "This invitation is no longer open.")
        })
    }

    /// Accepting while in another guild or when the guild is full is refused
    /// and keeps the invitation.
    pub fn answer_guild_invite(
        &self,
        id: i64,
        guild: i64,
        accept: bool,
        now: i64,
    ) -> Result<(), String> {
        self.guild(|tx| {
            sweep(tx, now)?;
            let open: bool = tx.query_row(
                "SELECT EXISTS(SELECT 1 FROM guild_invites WHERE guild_id=?1 AND character_id=?2)",
                [guild, id],
                |row| row.get(0),
            )?;
            need(open, "This invitation is no longer open.")?;
            if accept {
                return join(tx, guild, id, now);
            }
            tx.execute(
                "DELETE FROM guild_invites WHERE guild_id=?1 AND character_id=?2",
                [guild, id],
            )?;
            Ok(())
        })
    }

    pub fn guild_apply(&self, id: i64, guild: i64, apply: bool, now: i64) -> Result<(), String> {
        self.guild(|tx| {
            sweep(tx, now)?;
            if !apply {
                tx.execute(
                    "DELETE FROM guild_applications WHERE guild_id=?1 AND character_id=?2",
                    [guild, id],
                )?;
                return Ok(());
            }
            need(membership(tx, id)?.is_none(), "Leave your guild first.")?;
            let known: bool = tx.query_row(
                "SELECT EXISTS(SELECT 1 FROM guilds WHERE id=?1)",
                [guild],
                |row| row.get(0),
            )?;
            need(known, "This guild no longer exists.")?;
            need(
                count(tx, "guild_applications", "character_id", id)? < APPLICATIONS_EACH,
                "You have 5 open applications. Withdraw one first.",
            )?;
            need(
                count(tx, "guild_applications", "guild_id", guild)? < APPLICATIONS,
                "This guild has too many applications. Try later.",
            )?;
            let added = tx.execute(
                "INSERT OR IGNORE INTO guild_applications(guild_id,character_id,at_ms)
                 VALUES(?1,?2,?3)",
                [guild, id, now],
            )?;
            need(added == 1, "You already applied.")
        })
    }

    pub fn answer_guild_application(
        &self,
        id: i64,
        target: i64,
        accept: bool,
        now: i64,
    ) -> Result<(), String> {
        self.guild(|tx| {
            sweep(tx, now)?;
            let me = manager(tx, id)?;
            let gone = tx.execute(
                "DELETE FROM guild_applications WHERE guild_id=?1 AND character_id=?2",
                [me.guild, target],
            )?;
            need(gone == 1, "This application is no longer open.")?;
            if accept {
                join(tx, me.guild, target, now)?;
            }
            Ok(())
        })
    }

    pub fn guild_kick(&self, id: i64, target: i64) -> Result<(), String> {
        self.guild(|tx| {
            let me = manager(tx, id)?;
            let other = fellow(tx, &me, id, target)?;
            need(
                other.role < me.role,
                "Managers can only remove ordinary members.",
            )?;
            tx.execute("DELETE FROM guild_members WHERE character_id=?1", [target])?;
            Ok(())
        })
    }

    pub fn guild_leave(&self, id: i64) -> Result<(), String> {
        self.guild(|tx| {
            need(
                mine(tx, id)?.role != OWNER,
                "Hand the guild to someone else first, or disband it.",
            )?;
            tx.execute("DELETE FROM guild_members WHERE character_id=?1", [id])?;
            Ok(())
        })
    }

    pub fn guild_promote(&self, id: i64, target: i64, promote: bool) -> Result<(), String> {
        self.guild(|tx| {
            let me = owner(tx, id)?;
            fellow(tx, &me, id, target)?;
            tx.execute(
                "UPDATE guild_members SET role=?1 WHERE character_id=?2",
                params![promote, target],
            )?;
            Ok(())
        })
    }

    /// The old owner stays on as a manager.
    pub fn guild_transfer(&self, id: i64, target: i64) -> Result<(), String> {
        self.guild(|tx| {
            let me = owner(tx, id)?;
            fellow(tx, &me, id, target)?;
            hand_over(tx, id, target)
        })
    }

    pub fn guild_permissions(
        &self,
        id: i64,
        target: i64,
        deposit: bool,
        withdraw: bool,
    ) -> Result<(), String> {
        self.guild(|tx| {
            let me = manager(tx, id)?;
            let other = fellow(tx, &me, id, target)?;
            need(
                other.role < me.role,
                "Only the owner can change what managers may do.",
            )?;
            tx.execute(
                "UPDATE guild_members SET can_deposit=?1,can_withdraw=?2 WHERE character_id=?3",
                params![deposit, withdraw, target],
            )?;
            Ok(())
        })
    }

    pub fn guild_motd(&self, id: i64, text: &str) -> Result<(), String> {
        self.guild(|tx| {
            let me = manager(tx, id)?;
            need(text.chars().count() <= 240, "The message is too long.")?;
            tx.execute(
                "UPDATE guilds SET motd=?1 WHERE id=?2",
                params![text, me.guild],
            )?;
            Ok(())
        })
    }

    pub fn guild_rename(&self, id: i64, name: &str, tag: &str, now: i64) -> Result<(), String> {
        self.guild(|tx| {
            let me = owner(tx, id)?;
            need(name != me.name || tag != me.tag, "Type a new name first.")?;
            valid_guild(name)?;
            valid_tag(tag)?;
            unused(tx, me.guild, name, tag)?;
            let last: i64 = tx.query_row(
                "SELECT renamed_ms FROM guilds WHERE id=?1",
                [me.guild],
                |row| row.get(0),
            )?;
            need(
                now >= last + RENAME_WAIT,
                "A guild can only be renamed once a week.",
            )?;
            tx.execute(
                "UPDATE guilds SET name=?1,tag=?2,renamed_ms=?3 WHERE id=?4",
                params![name, tag, now, me.guild],
            )?;
            Ok(())
        })
    }

    /// Close the guild. Items go back to whoever put them in, or to the owner
    /// if they left. The gold is shared equally. All of it waits in the mail.
    pub fn guild_disband(&self, id: i64, now: i64) -> Result<Vec<i64>, String> {
        self.guild(|tx| {
            let me = owner(tx, id)?;
            let members: Vec<i64> = tx
                .prepare("SELECT character_id FROM guild_members WHERE guild_id=?1")?
                .query_map([me.guild], |row| row.get(0))?
                .collect::<rusqlite::Result<_>>()?;
            for row in stored(tx, me.guild)? {
                let to = if members.contains(&row.depositor) {
                    row.depositor
                } else {
                    id
                };
                tx.execute(
                    "INSERT INTO mail(character_id,sender,item,at_ms) VALUES(?1,?2,?3,?4)",
                    params![to, me.name, serde_json::to_string(&row.item)?, now],
                )?;
            }
            let gold: i64 =
                tx.query_row("SELECT gold FROM guilds WHERE id=?1", [me.guild], |row| {
                    row.get(0)
                })?;
            let share = gold / members.len() as i64;
            for &member in &members {
                let rest = if member == id {
                    gold % members.len() as i64
                } else {
                    0
                };
                if share + rest > 0 {
                    tx.execute(
                        "INSERT INTO mail(character_id,sender,gold,at_ms) VALUES(?1,?2,?3,?4)",
                        params![member, me.name, share + rest, now],
                    )?;
                }
            }
            for table in [
                "guild_items",
                "guild_invites",
                "guild_applications",
                "guild_members",
            ] {
                tx.execute(
                    &format!("DELETE FROM {table} WHERE guild_id=?1"),
                    [me.guild],
                )?;
            }
            tx.execute("DELETE FROM guilds WHERE id=?1", [me.guild])?;
            Ok(members)
        })
    }

    /// Guilds whose owner stayed away too long go to the longest serving
    /// manager, or member, who was active in that time. Returns the guilds.
    pub fn guild_succession(&self, now: i64) -> Result<Vec<i64>, String> {
        self.guild(|tx| {
            let late: Vec<(i64, i64)> = tx
                .prepare(
                    "SELECT m.guild_id,m.character_id FROM guild_members m
                     LEFT JOIN character_seen s ON s.character_id=m.character_id
                     WHERE m.role=2 AND max(coalesce(s.at_ms,0),m.joined_ms)<?1",
                )?
                .query_map([now - OWNER_AWAY], |row| Ok((row.get(0)?, row.get(1)?)))?
                .collect::<rusqlite::Result<_>>()?;
            let mut changed = Vec::new();
            for (guild, old) in late {
                let heir: Option<i64> = tx
                    .query_row(
                        "SELECT m.character_id FROM guild_members m
                         JOIN character_seen s ON s.character_id=m.character_id
                         WHERE m.guild_id=?1 AND m.role<2 AND s.at_ms>=?2
                         ORDER BY m.role DESC,m.joined_ms,m.character_id LIMIT 1",
                        [guild, now - OWNER_AWAY],
                        |row| row.get(0),
                    )
                    .optional()?;
                if let Some(heir) = heir {
                    hand_over(tx, old, heir)?;
                    changed.push(guild);
                }
            }
            Ok(changed)
        })
    }

    pub fn guild_home(&self, id: i64, now: i64) -> Result<(Option<Membership>, Home), String> {
        self.guild(|tx| {
            sweep(tx, now)?;
            let me = membership(tx, id)?;
            let mut home = Home {
                mail: count(tx, "mail", "character_id", id)?,
                ..Home::default()
            };
            let Some(me) = me else {
                home.invites = tx
                    .prepare(
                        "SELECT g.id,g.name,'['||g.tag||']  from '||c.name,i.at_ms
                         FROM guild_invites i JOIN guilds g ON g.id=i.guild_id
                         JOIN characters c ON c.id=i.inviter
                         WHERE i.character_id=?1 ORDER BY i.at_ms",
                    )?
                    .query_map([id], pending)?
                    .collect::<rusqlite::Result<_>>()?;
                home.applications = tx
                    .prepare(
                        "SELECT g.id,g.name,'['||g.tag||']',a.at_ms FROM guild_applications a
                         JOIN guilds g ON g.id=a.guild_id
                         WHERE a.character_id=?1 ORDER BY a.at_ms",
                    )?
                    .query_map([id], pending)?
                    .collect::<rusqlite::Result<_>>()?;
                return Ok((None, home));
            };
            (home.motd, home.rename_at) = tx.query_row(
                "SELECT motd,renamed_ms+?2 FROM guilds WHERE id=?1",
                [me.guild, RENAME_WAIT],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )?;
            home.members = tx
                .prepare(
                    "SELECT m.character_id,c.name,m.role,m.can_deposit,m.can_withdraw,
                            coalesce(i.snapshot->'slots'->'main_hand'->>'tier',0),
                            coalesce(s.at_ms,0),m.joined_ms
                     FROM guild_members m JOIN characters c ON c.id=m.character_id
                     LEFT JOIN character_inventory i ON i.character_id=m.character_id
                     LEFT JOIN character_seen s ON s.character_id=m.character_id
                     WHERE m.guild_id=?1 ORDER BY m.role DESC,c.name",
                )?
                .query_map([me.guild], |row| {
                    let role = row.get(2)?;
                    Ok(Member {
                        id: row.get(0)?,
                        name: row.get(1)?,
                        role,
                        deposit: role == OWNER || row.get(3)?,
                        withdraw: role == OWNER || row.get(4)?,
                        tier: row.get(5)?,
                        seen: row.get(6)?,
                        joined: row.get(7)?,
                    })
                })?
                .collect::<rusqlite::Result<_>>()?;
            if me.manages() {
                home.invites = tx
                    .prepare(
                        "SELECT c.id,c.name,'by '||b.name,i.at_ms FROM guild_invites i
                         JOIN characters c ON c.id=i.character_id
                         JOIN characters b ON b.id=i.inviter
                         WHERE i.guild_id=?1 ORDER BY i.at_ms",
                    )?
                    .query_map([me.guild], pending)?
                    .collect::<rusqlite::Result<_>>()?;
                home.applications = tx
                    .prepare(
                        "SELECT c.id,c.name,'',a.at_ms FROM guild_applications a
                         JOIN characters c ON c.id=a.character_id
                         WHERE a.guild_id=?1 ORDER BY a.at_ms",
                    )?
                    .query_map([me.guild], pending)?
                    .collect::<rusqlite::Result<_>>()?;
            }
            Ok((Some(me), home))
        })
    }

    /// Guilds whose name or tag contains the text, largest first.
    pub fn guild_directory(&self, id: i64, text: &str) -> Result<Vec<Card>, String> {
        self.guild(|tx| {
            Ok(tx
                .prepare(
                    "SELECT g.id,g.name,g.tag,
                            (SELECT count(*) FROM guild_members m WHERE m.guild_id=g.id) size,
                            EXISTS(SELECT 1 FROM guild_applications a
                                   WHERE a.guild_id=g.id AND a.character_id=?1)
                     FROM guilds g WHERE instr(lower(g.name),lower(?2))>0
                                      OR instr(lower(g.tag),lower(?2))>0
                     ORDER BY size DESC,g.name LIMIT ?3",
                )?
                .query_map(params![id, text, DIRECTORY_ROWS], |row| {
                    Ok(Card {
                        id: row.get(0)?,
                        name: row.get(1)?,
                        tag: row.get(2)?,
                        members: row.get(3)?,
                        applied: row.get(4)?,
                    })
                })?
                .collect::<rusqlite::Result<_>>()?)
        })
    }

    pub fn guild_bank(&self, id: i64) -> Result<(Membership, i64, Vec<Stored>), String> {
        self.guild(|tx| {
            let me = mine(tx, id)?;
            let gold = tx.query_row("SELECT gold FROM guilds WHERE id=?1", [me.guild], |row| {
                row.get(0)
            })?;
            let items = stored(tx, me.guild)?;
            Ok((me, gold, items))
        })
    }

    pub fn guild_log(&self, id: i64) -> Result<Vec<LogRow>, String> {
        self.guild(|tx| {
            let me = manager(tx, id)?;
            Ok(tx
                .prepare(
                    "SELECT name,deposit,coalesce(item_key,''),tier,amount,at_ms FROM guild_log
                     WHERE guild_id=?1 ORDER BY id DESC LIMIT ?2",
                )?
                .query_map([me.guild, LOG_ROWS], |row| {
                    Ok(LogRow {
                        name: row.get(0)?,
                        deposit: row.get(1)?,
                        key: row.get(2)?,
                        tier: row.get(3)?,
                        amount: row.get(4)?,
                        at: row.get(5)?,
                    })
                })?
                .collect::<rusqlite::Result<_>>()?)
        })
    }

    /// Move an item from a bag into the guild bank. `side` is the bag without
    /// it and `limit` the largest stack.
    pub fn guild_deposit(
        &self,
        side: &TradeSide,
        item: &BagItem,
        limit: i32,
        now: i64,
    ) -> Result<(), String> {
        self.guild(|tx| {
            let me = mine(tx, side.id)?;
            need(me.deposit, "You may not put things into the guild bank.")?;
            save_bag(tx, side)?;
            if let Some(instance) = &item.instance_id {
                item_history::transfer(tx, instance, Some(side.id), None, "guild_deposit", now)?;
            }
            let mut rows = stored(tx, me.guild)?;
            let mut left = item.count;
            for row in &mut rows {
                let same = !row.locked
                    && row.depositor == side.id
                    && row.item.instance_id.is_none()
                    && item.instance_id.is_none()
                    && (&row.item.key, row.item.tier, row.item.definition)
                        == (&item.key, item.tier, item.definition);
                let moved = left.min(limit - row.item.count);
                if same && moved > 0 {
                    row.item.count += moved;
                    left -= moved;
                    put(tx, me.guild, row)?;
                }
            }
            if left > 0 {
                let slot = (0..SLOTS)
                    .find(|slot| !rows.iter().any(|row| row.slot == *slot))
                    .ok_or("The guild bank is full.")?;
                tx.execute("UPDATE guilds SET serial=serial+1 WHERE id=?1", [me.guild])?;
                let uid =
                    tx.query_row("SELECT serial FROM guilds WHERE id=?1", [me.guild], |row| {
                        row.get(0)
                    })?;
                let row = Stored {
                    slot,
                    item: BagItem {
                        uid,
                        ..item.quantity(left)
                    },
                    depositor: side.id,
                    owner: String::new(),
                    locked: false,
                };
                put(tx, me.guild, &row)?;
            }
            record(
                tx,
                me.guild,
                side.id,
                true,
                Some(item),
                i64::from(item.count),
                now,
            )
        })
    }

    /// Take from the guild bank. `pack` puts the item into the player's bag.
    pub fn guild_withdraw(
        &self,
        id: i64,
        slot: i64,
        uid: i64,
        count: i32,
        now: i64,
        pack: impl FnOnce(&BagItem) -> Result<TradeSide, String>,
    ) -> Result<(), String> {
        self.guild(|tx| {
            let me = mine(tx, id)?;
            need(me.withdraw, "You may not take things from the guild bank.")?;
            let mut row = item_at(tx, me.guild, slot, uid)?;
            need(!row.locked || me.manages(), "This item is locked.")?;
            need(
                (1..=row.item.count).contains(&count)
                    && (count == row.item.count || row.item.instance_id.is_none()),
                "Invalid quantity.",
            )?;
            let taken = row.item.quantity(count);
            let side = pack(&taken)?;
            if let Some(instance) = &taken.instance_id {
                item_history::transfer(tx, instance, None, Some(id), "guild_withdraw", now)?;
            }
            save_bag(tx, &side)?;
            if count == row.item.count {
                tx.execute(
                    "DELETE FROM guild_items WHERE guild_id=?1 AND slot=?2",
                    [me.guild, slot],
                )?;
            } else {
                row.item.count -= count;
                put(tx, me.guild, &row)?;
            }
            record(tx, me.guild, id, false, Some(&taken), i64::from(count), now)
        })
    }

    /// Move gold between a bag and the guild bank. A deposit is positive.
    pub fn guild_gold(&self, side: &TradeSide, amount: i64, now: i64) -> Result<(), String> {
        self.guild(|tx| {
            let me = mine(tx, side.id)?;
            if amount > 0 {
                need(me.deposit, "You may not put things into the guild bank.")?;
            } else {
                need(me.withdraw, "You may not take things from the guild bank.")?;
            }
            let gold: i64 =
                tx.query_row("SELECT gold FROM guilds WHERE id=?1", [me.guild], |row| {
                    row.get(0)
                })?;
            let after = gold
                .checked_add(amount)
                .filter(|after| amount != 0 && *after >= 0)
                .ok_or("The guild bank does not have that much gold.")?;
            save_bag(tx, side)?;
            tx.execute("UPDATE guilds SET gold=?1 WHERE id=?2", [after, me.guild])?;
            record(tx, me.guild, side.id, amount > 0, None, amount.abs(), now)
        })
    }

    pub fn guild_lock(&self, id: i64, slot: i64, uid: i64, locked: bool) -> Result<(), String> {
        self.guild(|tx| {
            let me = manager(tx, id)?;
            let mut row = item_at(tx, me.guild, slot, uid)?;
            row.locked = locked;
            put(tx, me.guild, &row)
        })
    }

    pub fn mail(&self, id: i64) -> Result<Vec<Letter>, String> {
        self.guild(|tx| {
            let rows: Vec<(i64, Option<String>, i64)> = tx
                .prepare("SELECT id,item,gold FROM mail WHERE character_id=?1 ORDER BY id")?
                .query_map([id], |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)))?
                .collect::<rusqlite::Result<_>>()?;
            rows.into_iter()
                .map(|(id, item, gold)| {
                    let item = item.map(|text| serde_json::from_str(&text)).transpose()?;
                    Ok(Letter { id, item, gold })
                })
                .collect()
        })
    }

    /// Hand over letters that already lie in the bag of `side`.
    pub fn collect_mail(
        &self,
        side: &TradeSide,
        letters: &[Letter],
        now: i64,
    ) -> Result<(), String> {
        self.guild(|tx| {
            for letter in letters {
                let gone = tx.execute(
                    "DELETE FROM mail WHERE id=?1 AND character_id=?2",
                    [letter.id, side.id],
                )?;
                need(gone == 1, "Already collected.")?;
                let instance = letter
                    .item
                    .as_ref()
                    .and_then(|item| item.instance_id.as_ref());
                if let Some(instance) = instance {
                    item_history::transfer(
                        tx,
                        instance,
                        None,
                        Some(side.id),
                        "guild_returned",
                        now,
                    )?;
                }
            }
            save_bag(tx, side)
        })
    }
}

fn item_at(tx: &Connection, guild: i64, slot: i64, uid: i64) -> Work<Stored> {
    stored(tx, guild)?
        .into_iter()
        .find(|row| row.slot == slot && row.item.uid == uid)
        .ok_or_else(|| "Someone else changed this item. Try again.".into())
}

fn hand_over(tx: &Connection, old: i64, new: i64) -> Work<()> {
    tx.execute(
        "UPDATE guild_members SET role=1,can_deposit=1,can_withdraw=1 WHERE character_id=?1",
        [old],
    )?;
    tx.execute(
        "UPDATE guild_members SET role=2 WHERE character_id=?1",
        [new],
    )?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    const NOW: i64 = 1_800_000_000_000;

    /// Characters 1 to `count`, named Hero1 and so on, each with 100 gold.
    fn store(count: i64) -> (tempfile::TempDir, Store) {
        let directory = tempfile::tempdir().unwrap();
        let store = Store::open(directory.path().join("guild.sqlite")).unwrap();
        for id in 1..=count {
            let connection = store.connect().unwrap();
            connection
                .execute(
                    "INSERT INTO accounts(id,username,password) VALUES(?1,'Hero'||?1,'')",
                    [id],
                )
                .unwrap();
            connection
                .execute(
                    "INSERT INTO characters(id,account_id,name,region) VALUES(?1,?1,'Hero'||?1,'town')",
                    [id],
                )
                .unwrap();
            drop(connection);
            store.inventory(id, r#"{"rev":0,"gold":100}"#).unwrap();
        }
        (directory, store)
    }

    /// Guild 1 of character 1 with the others as members.
    fn guild(count: i64) -> (tempfile::TempDir, Store) {
        let (directory, store) = store(count);
        store.create_guild(1, "First Light", "FL", NOW).unwrap();
        for id in 2..=count {
            add(&store, id);
        }
        (directory, store)
    }

    fn add(store: &Store, id: i64) {
        store
            .connect()
            .unwrap()
            .execute(
                "INSERT INTO guild_members(character_id,guild_id,joined_ms) VALUES(?1,1,?2)",
                [id, NOW + id],
            )
            .unwrap();
    }

    fn side(id: i64, revision: i64, body: &str) -> TradeSide {
        TradeSide {
            id,
            revision,
            snapshot: format!(r#"{{"rev":{},{body}}}"#, revision + 1),
            instances: Vec::new(),
        }
    }

    fn ore(uid: i64, count: i32) -> BagItem {
        serde_json::from_value(serde_json::json!({
            "uid": uid, "key": "ore", "tier": 1, "count": count, "definition": 1
        }))
        .unwrap()
    }

    fn refused<T: std::fmt::Debug>(result: Result<T, String>, part: &str) {
        let text = result.unwrap_err();
        assert!(text.contains(part), "{text}");
    }

    #[test]
    fn names_and_tags_are_checked_and_unique() {
        let (_directory, store) = store(3);
        for (name, tag) in [
            ("Ab", "OK"),
            ("Two  spaces", "OK"),
            ("Good Name", "toolong"),
            ("Good Name", "ab"),
            ("Good Name", "A-B"),
            ("Good Name", ""),
            ("Good Name", "GM"),
            ("Good Name", "KKK"),
            ("The Admins", "OK"),
            ("Shi t Lords", "OK"),
        ] {
            assert!(
                store.create_guild(1, name, tag, NOW).is_err(),
                "{name} {tag}"
            );
        }
        store.create_guild(1, "First Light", "FL", NOW).unwrap();
        refused(
            store.create_guild(1, "Other", "OT", NOW),
            "Already in a guild",
        );
        refused(store.create_guild(2, "FIRST light", "XY", NOW), "name");
        refused(store.create_guild(2, "Second", "FL", NOW), "tag");
        store.create_guild(2, "Second", "SE", NOW).unwrap();

        refused(store.guild_rename(1, "Second", "FL", NOW), "name");
        store.guild_rename(1, "Last Light", "LL", NOW).unwrap();
        refused(
            store.guild_rename(1, "Again", "LL", NOW + DAY),
            "once a week",
        );
        store
            .guild_rename(1, "Again", "LL", NOW + RENAME_WAIT)
            .unwrap();
        let place = store.membership(1).unwrap().unwrap();
        assert_eq!((place.guild, place.name.as_str()), (1, "Again"));
    }

    #[test]
    fn invitations_wait_lapse_and_can_be_cancelled() {
        let (_directory, store) = store(4);
        store.create_guild(1, "First Light", "FL", NOW).unwrap();
        refused(
            store.guild_invite(1, Target::Name("Nobody"), NOW),
            "No character",
        );
        store.guild_invite(1, Target::Name("hero2"), NOW).unwrap();
        refused(store.guild_invite(1, Target::Id(3), NOW + 1_000), "Wait 9s");
        let later = NOW + INVITE_WAIT;
        refused(
            store.guild_invite(1, Target::Id(2), later),
            "Already invited",
        );
        store.guild_invite(1, Target::Id(3), later).unwrap();
        store
            .guild_invite(1, Target::Id(4), later + INVITE_WAIT)
            .unwrap();

        let (_, home) = store.guild_home(2, NOW).unwrap();
        assert_eq!(home.invites[0].name, "First Light");
        store.answer_guild_invite(2, 1, false, later).unwrap();
        refused(
            store.answer_guild_invite(2, 1, true, later),
            "no longer open",
        );
        store.cancel_guild_invite(1, 3).unwrap();
        refused(
            store.answer_guild_invite(3, 1, true, later),
            "no longer open",
        );
        refused(
            store.answer_guild_invite(4, 1, true, NOW + 8 * DAY),
            "no longer open",
        );
    }

    #[test]
    fn accepting_while_in_another_guild_is_refused_and_keeps_the_invitation() {
        let (_directory, store) = store(2);
        store.create_guild(1, "First Light", "FL", NOW).unwrap();
        store.create_guild(2, "Second", "SE", NOW).unwrap();
        store.guild_invite(1, Target::Id(2), NOW).unwrap();
        refused(
            store.answer_guild_invite(2, 1, true, NOW),
            "Already in a guild",
        );
        store.guild_disband(2, NOW).unwrap();
        store.answer_guild_invite(2, 1, true, NOW).unwrap();
        assert_eq!(store.membership(2).unwrap().unwrap().guild, 1);
        // Leaving and coming back is allowed.
        store.guild_leave(2).unwrap();
        store
            .guild_invite(1, Target::Id(2), NOW + INVITE_WAIT)
            .unwrap();
        store
            .answer_guild_invite(2, 1, true, NOW + INVITE_WAIT)
            .unwrap();
    }

    #[test]
    fn many_at_once_never_push_a_guild_over_fifty() {
        let (_directory, store) = store(60);
        store.create_guild(1, "First Light", "FL", NOW).unwrap();
        for id in 2..=46 {
            add(&store, id);
        }
        for id in 47..=60 {
            store
                .connect()
                .unwrap()
                .execute("INSERT INTO guild_invites VALUES(1,?1,1,?2)", [id, NOW])
                .unwrap();
        }
        let joined = std::thread::scope(|scope| {
            let store = &store;
            let tries: Vec<_> = (47..=60)
                .map(|id| scope.spawn(move || store.answer_guild_invite(id, 1, true, NOW)))
                .collect();
            tries
                .into_iter()
                .map(|run| run.join().unwrap())
                .filter(Result::is_ok)
                .count()
        });
        assert_eq!(joined, 4);
        assert_eq!(store.guild_members(1).unwrap().len() as i64, MEMBERS);
    }

    #[test]
    fn roles_decide_who_may_do_what() {
        let (_directory, store) = guild(5);
        refused(store.guild_promote(2, 3, true), "Only the owner");
        store.guild_promote(1, 2, true).unwrap();
        store.guild_promote(1, 3, true).unwrap();
        refused(store.guild_kick(4, 5), "managers");
        refused(store.guild_kick(2, 1), "ordinary members");
        refused(store.guild_kick(2, 3), "ordinary members");
        refused(store.guild_permissions(2, 3, true, true), "Only the owner");
        refused(store.guild_permissions(4, 5, true, true), "managers");
        refused(store.guild_rename(2, "Mine", "ME", NOW), "Only the owner");
        refused(store.guild_disband(2, NOW), "Only the owner");
        refused(store.guild_leave(1), "Hand the guild");
        refused(store.guild_log(4), "managers");
        refused(store.guild_motd(4, "hi"), "managers");
        store.guild_motd(2, "Raid at eight").unwrap();
        store.guild_permissions(2, 4, false, true).unwrap();
        store.guild_kick(2, 5).unwrap();
        store.guild_promote(1, 3, false).unwrap();
        store.guild_transfer(1, 2).unwrap();
        let role = |id| store.membership(id).unwrap().unwrap().role;
        assert_eq!((role(1), role(2), role(3)), (MANAGER, OWNER, MEMBER));
        store.guild_leave(1).unwrap();
        let (_, home) = store.guild_home(3, NOW).unwrap();
        assert_eq!(home.members.len(), 3);
        assert_eq!(home.motd, "Raid at eight");
    }

    #[test]
    fn applications_are_answered_by_managers() {
        let (_directory, store) = store(4);
        store.create_guild(1, "First Light", "FL", NOW).unwrap();
        store.create_guild(2, "Second", "SE", NOW).unwrap();
        refused(store.guild_apply(2, 1, true, NOW), "Leave your guild");
        store.guild_apply(3, 1, true, NOW).unwrap();
        store.guild_apply(3, 2, true, NOW).unwrap();
        store.guild_apply(4, 1, true, NOW).unwrap();
        refused(store.guild_apply(3, 1, true, NOW), "already applied");
        refused(store.guild_invite(1, Target::Id(3), NOW), "already applied");
        assert!(store.guild_directory(3, "LIGHT").unwrap()[0].applied);
        assert!(store.guild_directory(3, "zzz").unwrap().is_empty());
        store.answer_guild_application(1, 3, true, NOW).unwrap();
        store.answer_guild_application(1, 4, false, NOW).unwrap();
        // Joining one guild ends the other application.
        refused(
            store.answer_guild_application(2, 3, true, NOW),
            "no longer open",
        );
        assert!(store.membership(4).unwrap().is_none());
    }

    #[test]
    fn the_bank_checks_access_stacks_locks_and_logs() {
        let (_directory, store) = guild(3);
        store
            .guild_deposit(&side(2, 0, r#""gold":100"#), &ore(7, 60), 99, NOW)
            .unwrap();
        store
            .guild_deposit(&side(2, 1, r#""gold":100"#), &ore(8, 60), 99, NOW)
            .unwrap();
        // Someone else's ore stays separate, so it can go back to them.
        store
            .guild_deposit(&side(3, 0, r#""gold":100"#), &ore(9, 5), 99, NOW)
            .unwrap();
        let counts = || -> Vec<(i64, i32)> {
            let (_, _, items) = store.guild_bank(1).unwrap();
            items
                .iter()
                .map(|row| (row.depositor, row.item.count))
                .collect()
        };
        assert_eq!(counts(), [(2, 99), (2, 21), (3, 5)]);

        let (_, _, items) = store.guild_bank(2).unwrap();
        let (slot, uid) = (items[0].slot, items[0].item.uid);
        let pack = |id, revision| {
            move |_: &BagItem| -> Result<TradeSide, String> {
                Ok(side(id, revision, r#""gold":100"#))
            }
        };
        refused(
            store.guild_withdraw(2, slot, uid, 1, NOW, pack(2, 2)),
            "may not take",
        );
        store.guild_permissions(1, 2, false, true).unwrap();
        store.guild_lock(1, slot, uid, true).unwrap();
        refused(
            store.guild_withdraw(2, slot, uid, 1, NOW, pack(2, 2)),
            "locked",
        );
        store.guild_lock(1, slot, uid, false).unwrap();
        refused(
            store.guild_withdraw(2, slot, uid, 100, NOW, pack(2, 2)),
            "quantity",
        );
        refused(
            store.guild_withdraw(2, slot, 99, 1, NOW, pack(2, 2)),
            "changed",
        );
        // A bag that changed meanwhile leaves the bank alone.
        refused(
            store.guild_withdraw(2, slot, uid, 9, NOW, pack(2, 0)),
            "Bag changed",
        );
        assert_eq!(counts()[0], (2, 99));
        store
            .guild_withdraw(2, slot, uid, 9, NOW, pack(2, 2))
            .unwrap();
        assert_eq!(counts()[0], (2, 90));
        refused(
            store.guild_deposit(&side(2, 3, r#""gold":1"#), &ore(1, 1), 99, NOW),
            "may not put",
        );

        store
            .guild_gold(&side(3, 1, r#""gold":40"#), 60, NOW)
            .unwrap();
        refused(
            store.guild_gold(&side(3, 2, r#""gold":50"#), -10, NOW),
            "may not take",
        );
        refused(
            store.guild_gold(&side(1, 0, r#""gold":161"#), -61, NOW),
            "that much gold",
        );
        store
            .guild_gold(&side(1, 0, r#""gold":150"#), -50, NOW)
            .unwrap();
        assert_eq!(store.guild_bank(1).unwrap().1, 10);
        let log = store.guild_log(1).unwrap();
        assert_eq!(log.len(), 6);
        assert_eq!(
            (log[0].name.as_str(), log[0].deposit, log[0].amount),
            ("Hero1", false, 50)
        );
        assert_eq!((log[2].key.as_str(), log[2].amount), ("ore", 9));
    }

    #[test]
    fn a_full_bank_takes_nothing_more() {
        let (_directory, store) = guild(1);
        for slot in 0..SLOTS {
            store
                .connect()
                .unwrap()
                .execute(
                    "INSERT INTO guild_items VALUES(1,?1,?2,1,0)",
                    params![slot, serde_json::to_string(&ore(slot, 99)).unwrap()],
                )
                .unwrap();
        }
        refused(
            store.guild_deposit(&side(1, 0, r#""gold":100"#), &ore(1, 5), 99, NOW),
            "full",
        );
        assert!(store.inventory(1, "{}").unwrap().contains(r#""rev":0"#));
    }

    #[test]
    fn crafted_items_keep_their_history_through_the_bank_and_the_mail() {
        let (_directory, store) = guild(2);
        let sword = r#"{"uid":4,"key":"sword","tier":3,"count":1,"definition":9,"instanceId":"abc","craftedBy":"Hero2"}"#;
        let item: BagItem = serde_json::from_str(sword).unwrap();
        let connection = store.connect().unwrap();
        connection
            .execute(
                "INSERT INTO item_instances VALUES('abc','sword',3,2,'Hero2',2,0)",
                [],
            )
            .unwrap();
        connection
            .execute(
                "UPDATE character_inventory SET snapshot=?1 WHERE character_id=2",
                [format!(r#"{{"rev":0,"gold":100,"slots":{{"0":{sword}}}}}"#)],
            )
            .unwrap();
        drop(connection);
        store
            .guild_deposit(&side(2, 0, r#""gold":100"#), &item, 1, NOW)
            .unwrap();
        store
            .guild_gold(&side(1, 0, r#""gold":0"#), 100, NOW)
            .unwrap();
        let history = || -> Vec<(Option<i64>, String)> {
            store
                .connect()
                .unwrap()
                .prepare("SELECT character_id,reason FROM item_ownership ORDER BY sequence")
                .unwrap()
                .query_map([], |row| Ok((row.get(0)?, row.get(1)?)))
                .unwrap()
                .map(Result::unwrap)
                .collect()
        };
        assert_eq!(history(), [(None, "guild_deposit".to_string())]);
        // The crafter gets a new account name while the sword is stored.
        store.rename(2, "Hero2", "Smith").unwrap().unwrap();

        let mut members = store.guild_disband(1, NOW).unwrap();
        members.sort_unstable();
        assert_eq!(members, [1, 2]);
        assert!(store.membership(1).unwrap().is_none());
        assert!(store.guild_directory(1, "").unwrap().is_empty());
        let owner = store.mail(1).unwrap();
        assert_eq!((owner.len(), owner[0].gold), (1, 50));
        let crafter = store.mail(2).unwrap();
        assert_eq!(crafter.len(), 2);
        let sword = crafter[0].item.clone().unwrap();
        assert_eq!(sword.crafted_by.as_deref(), Some("Smith"));
        let bag = format!(
            r#""gold":150,"slots":{{"0":{}}}"#,
            serde_json::to_string(&sword).unwrap()
        );
        store
            .collect_mail(&side(2, 1, &bag), &crafter, NOW)
            .unwrap();
        refused(
            store.collect_mail(&side(2, 2, &bag), &crafter, NOW),
            "Already collected",
        );
        assert!(store.mail(2).unwrap().is_empty());
        assert_eq!(history()[1], (Some(2), "guild_returned".to_string()));
        // The tag is free again.
        store.create_guild(2, "First Light", "FL", NOW).unwrap();
        assert_ne!(store.membership(2).unwrap().unwrap().guild, 1);
    }

    #[test]
    fn things_of_someone_who_left_go_to_the_owner() {
        let (_directory, store) = guild(2);
        store
            .guild_deposit(&side(2, 0, r#""gold":100"#), &ore(1, 5), 99, NOW)
            .unwrap();
        store.guild_leave(2).unwrap();
        store.guild_disband(1, NOW).unwrap();
        assert_eq!(store.mail(1).unwrap()[0].item.as_ref().unwrap().count, 5);
        assert!(store.mail(2).unwrap().is_empty());
    }

    #[test]
    fn an_absent_owner_is_replaced_by_someone_active() {
        let (_directory, store) = guild(4);
        let late = NOW + OWNER_AWAY + DAY;
        store.guild_promote(1, 3, true).unwrap();
        store.saw_characters(&[1, 2, 3, 4], NOW).unwrap();
        // Nobody else came back either: nothing changes.
        assert!(store.guild_succession(late).unwrap().is_empty());
        store.saw_characters(&[4], late).unwrap();
        store.saw_characters(&[3], late).unwrap();
        assert_eq!(store.guild_succession(late).unwrap(), [1]);
        let role = |id| store.membership(id).unwrap().unwrap().role;
        assert_eq!((role(1), role(3)), (MANAGER, OWNER));
        // Without an active manager the longest serving member takes over.
        let later = late + OWNER_AWAY + DAY;
        store.saw_characters(&[2, 4], later).unwrap();
        store.guild_succession(later).unwrap();
        assert_eq!((role(2), role(3)), (OWNER, MANAGER));
        assert!(store.guild_succession(later).unwrap().is_empty());
    }
}
