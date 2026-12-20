package com.example.mmo.persistence;

import com.example.mmo.game.MovementState.Location;
import com.example.mmo.game.navigation.NavigationMap.Point;
import com.example.mmo.security.PasswordHasher;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.nio.file.*;
import java.sql.*;
import java.util.*;

public final class PlayerStore {
    private final String url;
    public final AuctionRepository auction;
    public final BlackMarket market;
    public record Hero(int id, String name, String region, Location location, int look) {}
    public record DashboardCharacter(int id, long accountId, String username, String name, String region,
                                    Location location, String inventory, String combat) {}

    public PlayerStore(Path file) throws Exception {
        Files.createDirectories(file.toAbsolutePath().getParent());
        url = "jdbc:sqlite:" + file.toAbsolutePath();
        try (var db = open(); var sql = db.createStatement()) {
            sql.execute("PRAGMA journal_mode=WAL");
            sql.execute("CREATE TABLE IF NOT EXISTS raid_clock(skill TEXT PRIMARY KEY,ready_ms INTEGER NOT NULL)");
            sql.execute("""
                CREATE TABLE IF NOT EXISTS arena_rank(
                  character_id INTEGER PRIMARY KEY REFERENCES characters(id), rating INTEGER NOT NULL DEFAULT 1000,
                  wins INTEGER NOT NULL DEFAULT 0, losses INTEGER NOT NULL DEFAULT 0, draws INTEGER NOT NULL DEFAULT 0)
                """);
            sql.execute("""
                CREATE TABLE IF NOT EXISTS chat_log(
                  id INTEGER PRIMARY KEY, sent_ms INTEGER NOT NULL, account_id INTEGER NOT NULL,
                  character_id INTEGER NOT NULL, sender TEXT NOT NULL, region TEXT NOT NULL,
                  channel TEXT NOT NULL, recipient TEXT, message TEXT NOT NULL)
                """);
            sql.execute("CREATE INDEX IF NOT EXISTS chat_sender ON chat_log(account_id,channel,sent_ms)");
            sql.execute("""
                CREATE TABLE IF NOT EXISTS accounts(
                  id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE, password TEXT NOT NULL)
                """);
            sql.execute("""
                CREATE TABLE IF NOT EXISTS characters(
                  id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts(id),
                  name TEXT NOT NULL COLLATE NOCASE, region TEXT NOT NULL,
                  x INTEGER, z INTEGER, height INTEGER, end_x INTEGER, end_z INTEGER, end_height INTEGER,
                  progress INTEGER, look INTEGER NOT NULL DEFAULT 0, UNIQUE(account_id,name))
                """);
            ItemHistory.initialize(sql);
            market=new BlackMarket(this,sql);
            try (var columns=db.getMetaData().getColumns(null,null,"characters","look")) {
                if (!columns.next()) sql.execute("ALTER TABLE characters ADD COLUMN look INTEGER NOT NULL DEFAULT 0");
            }
            sql.execute("""
                CREATE TABLE IF NOT EXISTS character_combat(
                  character_id INTEGER PRIMARY KEY REFERENCES characters(id), state TEXT NOT NULL)
                """);
            sql.execute("""
                CREATE TABLE IF NOT EXISTS character_inventory(
                  character_id INTEGER PRIMARY KEY REFERENCES characters(id),
                  revision INTEGER NOT NULL, snapshot TEXT NOT NULL)
                """);
            sql.execute("""
                CREATE TABLE IF NOT EXISTS character_quests(
                  character_id INTEGER NOT NULL REFERENCES characters(id),
                  quest_id TEXT NOT NULL,
                  state TEXT NOT NULL CHECK(state IN ('active','completed')),
                  progress_json TEXT NOT NULL,
                  definition_version INTEGER NOT NULL,
                  started_at INTEGER NOT NULL,
                  completed_at INTEGER,
                  updated_at INTEGER NOT NULL,
                  PRIMARY KEY(character_id, quest_id))
                """);
            sql.execute("CREATE INDEX IF NOT EXISTS quest_state ON character_quests(quest_id,state)");
            sql.execute("CREATE TABLE IF NOT EXISTS schema_migration(name TEXT PRIMARY KEY)");
            sql.execute("""
                CREATE TABLE IF NOT EXISTS character_action_log(
                  id INTEGER PRIMARY KEY, character_id INTEGER NOT NULL, action TEXT NOT NULL,
                  details TEXT NOT NULL, created_at INTEGER NOT NULL)
                """);
            sql.execute("""
                CREATE TABLE IF NOT EXISTS gold_ledger(
                  id INTEGER PRIMARY KEY, character_id INTEGER NOT NULL, currency TEXT NOT NULL,
                  delta INTEGER NOT NULL, balance_after INTEGER NOT NULL, reason TEXT NOT NULL,
                  created_at INTEGER NOT NULL)
                """);
        }
        migrateLegacyQuests();
        auction = new AuctionRepository(this);
    }

    /** One-time conversion of the old snapshot.quests map into character_quests. */
    private void migrateLegacyQuests() throws SQLException {
        try (var db = open()) {
            try (var marker = db.prepareStatement("SELECT 1 FROM schema_migration WHERE name='legacy_quests'")) {
                try (var rows = marker.executeQuery()) { if (rows.next()) return; }
            }
            db.setAutoCommit(false);
            try (var query = db.prepareStatement("SELECT character_id,snapshot FROM character_inventory");
                 var insert = db.prepareStatement("""
                         INSERT OR IGNORE INTO character_quests
                         (character_id,quest_id,state,progress_json,definition_version,started_at,completed_at,updated_at)
                         VALUES(?,?,?,'{}',0,?,?,?)""");
                 var migration = db.prepareStatement("INSERT INTO schema_migration(name) VALUES('legacy_quests')")) {
                long now = System.currentTimeMillis();
                try (var rows = query.executeQuery()) {
                    while (rows.next()) {
                        try {
                            var root = JsonParser.parseString(rows.getString(2)).getAsJsonObject();
                            if (!root.has("quests") || !root.get("quests").isJsonObject()) continue;
                            for (var entry : root.getAsJsonObject("quests").entrySet()) {
                                if (!entry.getValue().isJsonPrimitive() || !entry.getValue().getAsJsonPrimitive().isNumber()) continue;
                                int old = entry.getValue().getAsInt();
                                if (old != 1 && old != 2) continue;
                                insert.setInt(1, rows.getInt(1));
                                insert.setString(2, entry.getKey());
                                insert.setString(3, old == 2 ? "completed" : "active");
                                insert.setLong(4, now);
                                if (old == 2) insert.setLong(5, now); else insert.setNull(5, Types.INTEGER);
                                insert.setLong(6, now);
                                insert.executeUpdate();
                            }
                        } catch (RuntimeException ignored) { /* leave unreadable historical snapshots untouched */ }
                    }
                }
                migration.executeUpdate();
                db.commit();
            } catch (SQLException e) {
                db.rollback();
                throw e;
            }
        }
    }

    public String username(int id) throws SQLException {
        try (var db=open()) { return ItemHistory.username(db,id); }
    }

    public long broodReady() throws SQLException {
        try(var db=open(); var query=db.createStatement();
            var row=query.executeQuery("SELECT ready_ms FROM raid_clock WHERE skill='brood'")) {
            return row.next()?row.getLong(1):0;
        }
    }

    public boolean claimBrood(long now,long ready) throws SQLException {
        try(var db=open(); var update=db.prepareStatement("""
                INSERT INTO raid_clock VALUES('brood',?)
                ON CONFLICT(skill) DO UPDATE SET ready_ms=excluded.ready_ms WHERE raid_clock.ready_ms<=?
                """)) {
            update.setLong(1,ready);
            update.setLong(2,now);
            return update.executeUpdate()==1;
        }
    }

    public String inventory(int id, String initial) throws SQLException {
        try (var db = open();
             var seed = db.prepareStatement("INSERT OR IGNORE INTO character_inventory VALUES(?,0,?)");
             var query = db.prepareStatement("SELECT snapshot FROM character_inventory WHERE character_id=?")) {
            seed.setInt(1, id);
            seed.setString(2, initial);
            seed.executeUpdate();
            query.setInt(1, id);
            try (var rows = query.executeQuery()) {
                if (!rows.next()) throw new SQLException("Missing inventory");
                return rows.getString(1);
            }
        }
    }

    // One conditional write covers the bag, worn gear, vault, escrow and drops.
    public boolean saveInventory(int id, long revision, String snapshot) throws SQLException {
        return saveInventory(id, revision, snapshot, "inventory_updated");
    }

    public boolean saveInventory(int id, long revision, String snapshot, String reason) throws SQLException {
        return saveInventory(id,revision,snapshot,reason,null);
    }

    public boolean saveInventory(int id,long revision,String snapshot,String reason,BlackMarket.Sale sale) throws SQLException {
        try (var db = open()) {
            db.setAutoCommit(false);
            if (!saveInventory(db,id,revision,snapshot,reason)) {
                db.rollback();
                return false;
            }
            if(sale!=null) market.accept(db,sale);
            db.commit();
            return true;
        }
    }

    public record TradeSide(int id,long revision,String snapshot,String instance) {}
    public void exchange(TradeSide a,TradeSide b) throws SQLException {
        try(var db=open()) {
            db.setAutoCommit(false);
            long now=System.currentTimeMillis();
            if(a.instance!=null) ItemHistory.transfer(db,a.instance,a.id,b.id,"direct_trade",now);
            if(b.instance!=null) ItemHistory.transfer(db,b.instance,b.id,a.id,"direct_trade",now);
            for(var side:List.of(a,b)) {
                if(!saveInventory(db,side.id,side.revision,side.snapshot,"direct_trade")) {
                    db.rollback();
                    throw new IllegalArgumentException("Inventory changed. Trade cancelled.");
                }
            }
            db.commit();
        }
    }

    static boolean saveInventory(Connection db,int id,long revision,String snapshot) throws SQLException {
        return saveInventory(db,id,revision,snapshot,"auction_settlement");
    }

    static boolean saveInventory(Connection db,int id,long revision,String snapshot,String reason) throws SQLException {
        String old;
        try(var query=db.prepareStatement("SELECT snapshot FROM character_inventory WHERE character_id=? AND revision=?")) {
            query.setInt(1,id); query.setLong(2,revision);
            try(var rows=query.executeQuery()) { if(!rows.next()) return false; old=rows.getString(1); }
        }
        try (var save = db.prepareStatement("""
                UPDATE character_inventory SET revision=revision+1,snapshot=?
                WHERE character_id=? AND revision=?
                """)) {
            save.setString(1,snapshot); save.setInt(2,id); save.setLong(3,revision);
            if(save.executeUpdate()!=1) return false;
        }
        long now=System.currentTimeMillis();
        try(var action=db.prepareStatement("INSERT INTO character_action_log(character_id,action,details,created_at) VALUES(?,?,?,?)")) {
            action.setInt(1,id); action.setString(2,reason); action.setString(3,reason.replace('_',' ')); action.setLong(4,now); action.executeUpdate();
        }
        var before=JsonParser.parseString(old).getAsJsonObject();
        var after=JsonParser.parseString(snapshot).getAsJsonObject();
        ItemHistory.save(db,id,before,after,reason,now);
        long gold=balance(after,"gold"), bank=balance(after,"bank_gold");
        insertLedger(db,id,"gold",gold-balance(before,"gold"),gold,reason,now);
        insertLedger(db,id,"bank_gold",bank-balance(before,"bank_gold"),bank,reason,now);
        return true;
    }

    private static long balance(JsonObject snapshot,String field) {
        return snapshot.has(field) && !snapshot.get(field).isJsonNull()?snapshot.get(field).getAsLong():0;
    }

    private static void insertLedger(Connection db,int id,String currency,long delta,long balance,String reason,long now)
            throws SQLException {
        if (delta == 0) return;
        try (var row=db.prepareStatement("""
                INSERT INTO gold_ledger(character_id,currency,delta,balance_after,reason,created_at)
                VALUES(?,?,?,?,?,?)
                """)) {
            row.setInt(1,id); row.setString(2,currency); row.setLong(3,delta); row.setLong(4,balance);
            row.setString(5,reason); row.setLong(6,now); row.executeUpdate();
        }
    }

    public record QuestRow(String questId, String state, String progress, int definitionVersion,
                           long startedAt, Long completedAt, long updatedAt) {}

    public List<QuestRow> quests(int characterId) throws SQLException {
        var rows = new ArrayList<QuestRow>();
        try (var db = open(); var q = db.prepareStatement("""
                SELECT quest_id,state,progress_json,definition_version,started_at,completed_at,updated_at
                FROM character_quests WHERE character_id=? ORDER BY started_at,quest_id""")) {
            q.setInt(1, characterId);
            try (var result = q.executeQuery()) {
                while (result.next()) rows.add(new QuestRow(result.getString(1), result.getString(2),
                        result.getString(3), result.getInt(4), result.getLong(5),
                        result.getObject(6) == null ? null : result.getLong(6), result.getLong(7)));
            }
        }
        return rows;
    }

    public boolean acceptQuest(int characterId, String questId, String progress, int version, long now) throws SQLException {
        try (var db = open(); var q = db.prepareStatement("""
                INSERT OR IGNORE INTO character_quests
                (character_id,quest_id,state,progress_json,definition_version,started_at,updated_at)
                VALUES(?,?,'active',?,?,?,?)""")) {
            q.setInt(1, characterId); q.setString(2, questId); q.setString(3, progress);
            q.setInt(4, version); q.setLong(5, now); q.setLong(6, now);
            return q.executeUpdate() == 1;
        }
    }

    public boolean saveQuestProgress(int characterId, String questId, String progress, int version, long now) throws SQLException {
        try (var db = open(); var q = db.prepareStatement("""
                UPDATE character_quests SET progress_json=?,definition_version=?,updated_at=?
                WHERE character_id=? AND quest_id=? AND state='active'""")) {
            q.setString(1, progress); q.setInt(2, version); q.setLong(3, now);
            q.setInt(4, characterId); q.setString(5, questId);
            return q.executeUpdate() == 1;
        }
    }

    /** Complete inventory rewards and quest state in one transaction. */
    public boolean completeQuest(int characterId, long bagRevision, String snapshot, String questId,
                                 String progress, int version, long now) throws SQLException {
        try (var db = open()) {
            db.setAutoCommit(false);
            if (!saveInventory(db, characterId, bagRevision, snapshot, "quest_complete")) {
                db.rollback(); return false;
            }
            try (var q = db.prepareStatement("""
                    UPDATE character_quests SET state='completed',progress_json=?,definition_version=?,
                    completed_at=?,updated_at=? WHERE character_id=? AND quest_id=? AND state='active'""")) {
                q.setString(1, progress); q.setInt(2, version); q.setLong(3, now); q.setLong(4, now);
                q.setInt(5, characterId); q.setString(6, questId);
                if (q.executeUpdate() != 1) { db.rollback(); return false; }
            }
            db.commit();
            return true;
        }
    }

    public Map<String,Integer> activeQuestCounts() throws SQLException {
        var result = new TreeMap<String,Integer>();
        try (var db = open(); var q = db.prepareStatement(
                "SELECT quest_id,COUNT(*) FROM character_quests WHERE state='active' GROUP BY quest_id");
             var rows = q.executeQuery()) {
            while (rows.next()) result.put(rows.getString(1), rows.getInt(2));
        }
        return result;
    }

    public int activeQuestPlayers(String questId) throws SQLException {
        try (var db = open(); var q = db.prepareStatement(
                "SELECT COUNT(*) FROM character_quests WHERE quest_id=? AND state='active'")) {
            q.setString(1, questId);
            try (var rows = q.executeQuery()) { return rows.next() ? rows.getInt(1) : 0; }
        }
    }

    public List<Map<String,Object>> dashboardCharacters() throws SQLException {
        var result=new ArrayList<Map<String,Object>>();
        try (var db=open(); var q=db.prepareStatement("""
                SELECT c.id,c.account_id,a.username,c.name,c.region,c.x,c.z,c.height,c.end_x,c.end_z,c.end_height,c.progress,
                       i.snapshot inventory
                FROM characters c JOIN accounts a ON a.id=c.account_id
                LEFT JOIN character_inventory i ON i.character_id=c.id ORDER BY c.id
                """)) {
            try (var rows=q.executeQuery()) {
                while(rows.next()) {
                    var row=new LinkedHashMap<String,Object>();
                    row.put("character_id",rows.getInt("id")); row.put("account_id",rows.getLong("account_id"));
                    row.put("username",rows.getString("username")); row.put("name",rows.getString("name"));
                    row.put("region",rows.getString("region")); row.put("x",rows.getObject("x")==null?null:rows.getInt("x")/1000.0);
                    row.put("z",rows.getObject("z")==null?null:rows.getInt("z")/1000.0);
                    row.put("height",rows.getObject("height")==null?null:rows.getInt("height")/1000.0);
                    String snapshot=rows.getString("inventory");
                    JsonObject bag=snapshot==null?new JsonObject():JsonParser.parseString(snapshot).getAsJsonObject();
                    row.put("gold",balance(bag,"gold")); row.put("bank_gold",balance(bag,"bank_gold"));
                    result.add(row);
                }
            }
        }
        return result;
    }

    public Map<String,Object> dashboardCharacter(int id) throws SQLException {
        try (var db=open(); var q=db.prepareStatement("""
                SELECT c.id,c.account_id,a.username,c.name,c.region,c.x,c.z,c.height,c.end_x,c.end_z,c.end_height,c.progress,
                       i.snapshot,co.state combat
                FROM characters c JOIN accounts a ON a.id=c.account_id
                LEFT JOIN character_inventory i ON i.character_id=c.id
                LEFT JOIN character_combat co ON co.character_id=c.id WHERE c.id=?
                """)) {
            q.setInt(1,id);
            try (var row=q.executeQuery()) {
                if (!row.next()) return null;
                var result=new LinkedHashMap<String,Object>();
                result.put("character_id",row.getInt("id")); result.put("account_id",row.getLong("account_id"));
                result.put("username",row.getString("username")); result.put("name",row.getString("name"));
                result.put("region",row.getString("region"));
                result.put("position",row.getObject("x")==null?null:Map.of("x",row.getInt("x")/1000.0,
                        "z",row.getInt("z")/1000.0,"height",row.getInt("height")/1000.0));
                result.put("inventory",row.getString("snapshot")==null?Map.of():JsonParser.parseString(row.getString("snapshot")));
                result.put("combat",row.getString("combat"));
                return result;
            }
        }
    }

    public record Ranking(String name,int rating,int wins,int losses,int draws) {}
    public List<Ranking> arenaRanking() throws SQLException {
        var rows=new ArrayList<Ranking>();
        try(var db=open();var q=db.createStatement();var r=q.executeQuery("""
                SELECT c.name,r.rating,r.wins,r.losses,r.draws FROM arena_rank r
                JOIN characters c ON c.id=r.character_id ORDER BY rating DESC,wins DESC,c.id LIMIT 50
                """)) {
            while(r.next()) rows.add(new Ranking(r.getString(1),r.getInt(2),r.getInt(3),r.getInt(4),r.getInt(5)));
        }
        return rows;
    }
    public void rateArena(int a,int b,int result) throws SQLException {
        try(var db=open()) {
            db.setAutoCommit(false);
            try(var add=db.prepareStatement("INSERT OR IGNORE INTO arena_rank(character_id) VALUES(?)");
                var read=db.prepareStatement("SELECT rating FROM arena_rank WHERE character_id=?");
                var update=db.prepareStatement("UPDATE arena_rank SET rating=rating+?, wins=wins+?, losses=losses+?, draws=draws+? WHERE character_id=?")) {
                int gap=0;
                for(int id:new int[]{a,b}) {
                    add.setInt(1,id); add.executeUpdate();
                    read.setInt(1,id);
                    try(var r=read.executeQuery()){ r.next(); gap+=(id==a?-1:1)*r.getInt(1); }
                }
                int delta=(int)Math.round(32*((1+result)*.5-1/(1+Math.pow(10,gap/400.0))));
                for(int id:new int[]{a,b}) {
                    int score=id==a?result:-result;
                    update.setInt(1,id==a?delta:-delta); update.setInt(2,score>0?1:0);
                    update.setInt(3,score<0?1:0); update.setInt(4,score==0?1:0);
                    update.setInt(5,id); update.executeUpdate();
                }
                db.commit();
            } catch(SQLException e) { db.rollback(); throw e; }
        }
    }

    public record ChatRow(long id,long sentMs,int character,String sender,String region,
                          String channel,String recipient,String message) {}

    public List<ChatRow> chatHistory(String channel,String user,int before) throws SQLException {
        var result=new ArrayList<ChatRow>();
        try (var db=open(); var q=db.prepareStatement("""
                SELECT id,sent_ms,character_id,sender,region,channel,recipient,message FROM chat_log
                WHERE id < ? AND (?='' OR channel=?)
                  AND (?='' OR sender=? COLLATE NOCASE OR recipient=? COLLATE NOCASE)
                ORDER BY id DESC LIMIT 101
                """)) {
            q.setLong(1,before>0?before:Long.MAX_VALUE);
            q.setString(2,channel);
            q.setString(3,channel);
            for (int i=4;i<=6;i++) q.setString(i,user);
            try (var rows=q.executeQuery()) {
                while (rows.next()) result.add(new ChatRow(rows.getLong(1),rows.getLong(2),rows.getInt(3),
                        rows.getString(4),rows.getString(5),rows.getString(6),rows.getString(7),rows.getString(8)));
            }
        }
        return result;
    }

    public List<Map<String,Object>> dashboardLog(String table,int characterId,int limit) throws SQLException {
        if (!Set.of("character_action_log","gold_ledger").contains(table)) throw new IllegalArgumentException();
        var result=new ArrayList<Map<String,Object>>();
        String sql=characterId>0 ? "SELECT * FROM "+table+" WHERE character_id=? ORDER BY id DESC LIMIT ?"
                : "SELECT * FROM "+table+" ORDER BY id DESC LIMIT ?";
        try (var db=open(); var q=db.prepareStatement(sql)) {
            int i=1; if(characterId>0) q.setInt(i++,characterId); q.setInt(i,Math.clamp(limit,1,200));
            try (var rows=q.executeQuery()) {
                while(rows.next()) {
                    var item=new LinkedHashMap<String,Object>(); item.put("id",rows.getLong("id"));
                    item.put("character_id",rows.getInt("character_id"));
                    if(table.equals("gold_ledger")) {
                        item.put("currency",rows.getString("currency")); item.put("delta",rows.getLong("delta"));
                        item.put("balance_after",rows.getLong("balance_after")); item.put("reason",rows.getString("reason"));
                    } else { item.put("action",rows.getString("action")); item.put("details",rows.getString("details")); }
                    item.put("created_at",rows.getLong("created_at")); result.add(item);
                }
            }
        }
        return result;
    }

    public long createAdminAccount(String username,String password,String characterName) throws SQLException {
        if (!validName(username) || password==null || password.isBlank() || password.length()>128) return 0;
        String name=characterName==null || characterName.isBlank()?username:characterName.strip();
        if (!validName(name)) return 0;
        String hash=PasswordHasher.hash(password);
        try (var db=open()) {
            db.setAutoCommit(false);
            try (var add=db.prepareStatement("INSERT OR IGNORE INTO accounts(username,password) VALUES(?,?)")) {
                add.setString(1,username); add.setString(2,hash);
                if(add.executeUpdate()!=1) { db.rollback(); return 0; }
            }
            long id;
            try (var q=db.prepareStatement("SELECT id FROM accounts WHERE username=?")) {
                q.setString(1,username); try(var row=q.executeQuery()) { if(!row.next()) throw new SQLException("Created account missing"); id=row.getLong(1); }
            }
            insert(db,id,name,"town",0);
            db.commit();
            return id;
        }
    }


    // Run on the simulation thread. Persist before publication, including private messages.
    public long recordChat(long account, int character, String sender, String region, String channel,
                           String recipient, String message, long now) throws SQLException {
        long delay = switch(channel) {
            case "world" -> 10000;
            case "trade" -> 30000;
            default -> 0;
        };
        try (var db=open()) {
            if (delay>0) {
                try (var q=db.prepareStatement("SELECT max(sent_ms) FROM chat_log WHERE account_id=? AND channel=?")) {
                    q.setLong(1,account);
                    q.setString(2,channel);
                    try (var rows=q.executeQuery()) {
                        rows.next();
                        long remaining=rows.getLong(1)+delay-now;
                        if (!rows.wasNull() && remaining>0) return remaining;
                    }
                }
            }
            try (var add=db.prepareStatement("""
                    INSERT INTO chat_log(sent_ms,account_id,character_id,sender,region,channel,recipient,message)
                    VALUES(?,?,?,?,?,?,?,?)
                    """)) {
                add.setLong(1,now);
                add.setLong(2,account);
                add.setInt(3,character);
                add.setString(4,sender);
                add.setString(5,region);
                add.setString(6,channel);
                add.setString(7,recipient);
                add.setString(8,message);
                add.executeUpdate();
            }
        }
        return 0;
    }

    Connection open() throws SQLException {
        var db = DriverManager.getConnection(url);
        try (var sql = db.createStatement()) { sql.execute("PRAGMA foreign_keys=ON"); }
        return db;
    }

    public static boolean validName(String name) { return name.matches("[A-Za-z0-9_]{3,24}"); }

    public long authenticate(String user, String password, boolean register) throws SQLException {
        return authenticate(user,password,register,false);
    }

    public long authenticate(String user, String password, boolean register, boolean chooseFirstHero) throws SQLException {
        if (!validName(user) || password.isBlank() || password.length() > 128) return 0;
        try (var db = open()) {
            if (register) {
                String hash = PasswordHasher.hash(password);
                db.setAutoCommit(false);
                try (var add = db.prepareStatement("INSERT OR IGNORE INTO accounts(username,password) VALUES(?,?)")) {
                    add.setString(1, user);
                    add.setString(2, hash);
                    if (add.executeUpdate() == 0) { db.rollback(); return 0; }
                }
            }
            try (var find = db.prepareStatement("SELECT id,password FROM accounts WHERE username=?")) {
                find.setString(1, user);
                try (var row = find.executeQuery()) {
                    if (!row.next()) return 0;
                    long id = row.getLong(1);
                    if (!register) return PasswordHasher.verify(password, row.getString(2)) ? id : 0;
                    if (!chooseFirstHero) insert(db, id, user, "town",0);
                    db.commit();
                    return id;
                }
            }
        }
    }

    private boolean insert(Connection db, long account, String name, String region, int look) throws SQLException {
        try (var add = db.prepareStatement(
                "INSERT OR IGNORE INTO characters(account_id,name,region,look) VALUES(?,?,?,?)")) {
            add.setLong(1, account);
            add.setString(2, name);
            add.setString(3, region);
            add.setInt(4, look);
            return add.executeUpdate() == 1;
        }
    }

    public boolean create(long account, String name, String region) throws SQLException {
        return create(account,name,region,0);
    }

    // Four bits each, least significant first. Keep in sync with hero_style.gd.
    // Frame, build, face, haircut, accessory, hair dye, complexion, eyes.
    private static final int[] LOOK_COUNTS = {3,4,5,6,5,8,5,5};
    public static boolean validLook(int look) {
        for (int count: LOOK_COUNTS) {
            if ((look & 15) >= count) return false;
            look >>>= 4;
        }
        return true;
    }

    public boolean create(long account, String name, String region, int look) throws SQLException {
        if (!validLook(look) || !validName(name) || !Set.of("town","wetlands").contains(region) || list(account).size() >= 8)
            return false;
        try (var db = open()) { return insert(db, account, name, region,look); }
    }

    public record RosterEntry(int id, String name, String region, String inventory, int look) {}

    public List<RosterEntry> roster(long account) throws SQLException {
        var entries = new ArrayList<RosterEntry>();
        try (var db = open(); var find = db.prepareStatement("""
                SELECT c.id,c.name,c.region,i.snapshot,c.look FROM characters c
                LEFT JOIN character_inventory i ON i.character_id=c.id
                WHERE c.account_id=? ORDER BY c.id
                """)) {
            find.setLong(1, account);
            try (var rows = find.executeQuery()) {
                while (rows.next()) entries.add(new RosterEntry(rows.getInt(1), rows.getString(2),
                        rows.getString(3), rows.getString(4),rows.getInt(5)));
            }
        }
        return entries;
    }

    public List<Hero> list(long account) throws SQLException {
        var heroes = new ArrayList<Hero>();
        try (var db = open(); var find = db.prepareStatement(
                "SELECT * FROM characters WHERE account_id=? ORDER BY id")) {
            find.setLong(1, account);
            try (var rows = find.executeQuery()) {
                while (rows.next()) {
                    Location location = rows.getObject("x") == null ? null : new Location(
                            new Point(rows.getInt("x"), rows.getInt("z"), rows.getInt("height")),
                            new Point(rows.getInt("end_x"), rows.getInt("end_z"), rows.getInt("end_height")),
                            rows.getInt("progress"));
                    heroes.add(new Hero(rows.getInt("id"), rows.getString("name"), rows.getString("region"), location,rows.getInt("look")));
                }
            }
        }
        return heroes;
    }

    public void travel(int id, String origin, String destination, Point arrival) throws SQLException {
        // Region and both navigation anchors must survive even an immediate disconnect.
        try (var db = open(); var update = db.prepareStatement("""
                UPDATE characters SET region=?, x=?,z=?,height=?,end_x=?,end_z=?,end_height=?,progress=0
                WHERE id=? AND region=?
                """)) {
            update.setString(1,destination);
            for (int i : new int[]{2,5}) {
                update.setInt(i,arrival.x());
                update.setInt(i+1,arrival.y());
                update.setInt(i+2,arrival.height());
            }
            update.setInt(8,id);
            update.setString(9,origin);
            if (update.executeUpdate() != 1) throw new SQLException("Character region changed before travel");
        }
    }

    public String combat(int id) throws SQLException {
        try(var db=open(); var query=db.prepareStatement("SELECT state FROM character_combat WHERE character_id=?")) {
            query.setInt(1,id);
            try(var result=query.executeQuery()) { return result.next()?result.getString(1):null; }
        }
    }

    public void save(Map<Integer, Location> locations) throws SQLException {
        save(locations,Map.of());
    }

    public void save(Map<Integer,Location> locations,Map<Integer,String> combat) throws SQLException {
        if(locations.isEmpty() && combat.isEmpty()) return;
        try (var db = open(); var update = db.prepareStatement("""
                UPDATE characters SET x=?,z=?,height=?,end_x=?,end_z=?,end_height=?,progress=? WHERE id=?
                """)) {
            db.setAutoCommit(false);
            for (var entry : locations.entrySet()) {
                var loc = entry.getValue();
                int index = 1;
                for (var point : List.of(loc.start(), loc.end())) {
                    update.setInt(index++, point.x());
                    update.setInt(index++, point.y());
                    update.setInt(index++, point.height());
                }
                update.setInt(7, loc.progress());
                update.setInt(8, entry.getKey());
                if (update.executeUpdate() != 1) throw new SQLException("Character missing during save");
            }
            try(var upsert=db.prepareStatement("INSERT OR REPLACE INTO character_combat(character_id,state) VALUES(?,?)")) {
                for(var entry:combat.entrySet()) {
                    upsert.setInt(1,entry.getKey());
                    upsert.setString(2,entry.getValue());
                    upsert.executeUpdate();
                }
            }
            db.commit();
        }
    }
}
