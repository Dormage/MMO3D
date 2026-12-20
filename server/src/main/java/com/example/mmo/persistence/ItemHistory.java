package com.example.mmo.persistence;

import com.google.gson.JsonObject;
import java.sql.*;
import java.util.*;

/** Called inside the same transaction as the inventory revision and auction fills. */
final class ItemHistory {
    static void initialize(Statement sql) throws SQLException {
        sql.execute("""
            CREATE TABLE IF NOT EXISTS item_instances(
                id TEXT PRIMARY KEY, item_key TEXT NOT NULL, tier INTEGER NOT NULL,
                creator_character_id INTEGER NOT NULL REFERENCES characters(id),
                crafted_by TEXT NOT NULL, owner_id INTEGER REFERENCES characters(id),
                created_ms INTEGER NOT NULL)
            """);
        sql.execute("""
            CREATE TABLE IF NOT EXISTS item_ownership(
                sequence INTEGER PRIMARY KEY, instance_id TEXT NOT NULL REFERENCES item_instances(id),
                character_id INTEGER REFERENCES characters(id), username TEXT,
                reason TEXT NOT NULL, changed_ms INTEGER NOT NULL)
            """);
        sql.execute("CREATE INDEX IF NOT EXISTS ownership_chain ON item_ownership(instance_id,sequence)");
    }

    static String username(Connection db, int id) throws SQLException {
        try (var q = db.prepareStatement("SELECT username FROM characters JOIN accounts ON accounts.id=account_id WHERE characters.id=?")) {
            q.setInt(1,id);
            try (var row = q.executeQuery()) {
                if (!row.next()) throw new SQLException("Missing owner");
                return row.getString(1);
            }
        }
    }

    private static Map<String,JsonObject> items(JsonObject bag) throws SQLException {
        var items = new HashMap<String,JsonObject>();
        for (String section : List.of("slots","vault","drops")) {
            if (!bag.has(section)) continue;
            for (var entry : bag.getAsJsonObject(section).entrySet()) {
                var item = entry.getValue().getAsJsonObject();
                if (section.equals("drops")) {
                    if (!item.has("item") || item.get("item").isJsonNull()) continue;
                    item = item.getAsJsonObject("item");
                }
                if (!item.has("instanceId")) continue;
                if (items.put(item.get("instanceId").getAsString(),item) != null)
                    throw new SQLException("Duplicate crafted item");
            }
        }
        return items;
    }

    static void save(Connection db,int id,JsonObject before,JsonObject after,String reason,long now) throws SQLException {
        var old = items(before);
        for (var entry : items(after).entrySet()) {
            String uuid = entry.getKey();
            var prior = old.remove(uuid);
            var item = entry.getValue();
            if (prior!=null) {
                if (!prior.equals(item)) throw new SQLException("Crafted item changed identity");
                continue;
            }
            if (reason.equals("craft")) {
                try (var q = db.prepareStatement("""
                        INSERT INTO item_instances(id,item_key,tier,creator_character_id,crafted_by,owner_id,created_ms)
                        VALUES(?,?,?,?,?,?,?)""")) {
                    q.setString(1,uuid);
                    q.setString(2,item.get("key").getAsString());
                    q.setInt(3,item.get("tier").getAsInt());
                    q.setInt(4,id);
                    String creator = username(db,id);
                    if (!creator.equals(item.get("craftedBy").getAsString()))
                        throw new SQLException("Crafted item creator mismatch");
                    q.setString(5,creator);
                    q.setInt(6,id);
                    q.setLong(7,now);
                    q.executeUpdate();
                }
                log(db,uuid,id,reason,now);
            } else {
                if(reason.equals("boss_loot")) BlackMarket.claim(db,uuid,id,now);
                try (var q = db.prepareStatement("""
                        SELECT 1 FROM item_instances
                        WHERE id=? AND owner_id IS ? AND item_key=? AND tier=? AND crafted_by=?""")) {
                    q.setString(1,uuid);
                    q.setInt(2,id);
                    q.setString(3,item.get("key").getAsString());
                    q.setInt(4,item.get("tier").getAsInt());
                    q.setString(5,item.get("craftedBy").getAsString());
                    try (var row=q.executeQuery()) {
                        if (!row.next()) throw new SQLException("Unknown item or owner");
                    }
                }
            }
        }
        // Escrow keeps the seller as owner. Auction.match records the actual handoff.
        if (!reason.equals("auction_settlement") && !reason.equals("direct_trade"))
            for (String uuid : old.keySet()) {
                // A stale private drop can expire during an unrelated bag action.
                String end = reason;
                if (before.has("drops")) {
                    for (var drop : before.getAsJsonObject("drops").entrySet())
                        if (old.get(uuid).equals(drop.getValue().getAsJsonObject().get("item"))) end = "expire_drops";
                }
                transfer(db,uuid,id,null,end,now);
            }
    }

    static void transfer(Connection db,String uuid,Integer seller,Integer buyer,String reason,long now) throws SQLException {
        try (var q = db.prepareStatement("UPDATE item_instances SET owner_id=? WHERE id=? AND owner_id IS ?")) {
            q.setObject(1,buyer);
            q.setString(2,uuid);
            q.setObject(3,seller);
            if (q.executeUpdate()!=1) throw new SQLException("Crafted item owner mismatch");
        }
        log(db,uuid,buyer,reason,now);
    }

    private static void log(Connection db,String uuid,Integer owner,String reason,long now) throws SQLException {
        try (var q = db.prepareStatement("""
                INSERT INTO item_ownership(instance_id,character_id,username,reason,changed_ms)
                VALUES(?,?,?,?,?)""")) {
            q.setString(1,uuid);
            q.setObject(2,owner);
            q.setString(3,owner==null ? null : username(db,owner));
            q.setString(4,reason);
            q.setLong(5,now);
            q.executeUpdate();
        }
    }
}
