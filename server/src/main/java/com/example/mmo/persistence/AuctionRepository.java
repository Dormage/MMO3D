package com.example.mmo.persistence;

import java.sql.*;
import java.util.*;

/** One transaction covers all inventory revisions, open escrow and the fill ledger. */
public final class AuctionRepository {
    public record Order(int id, int owner, String key, int tier, boolean sell, int count,
                        int price, long uid, int definition) {
        public Order remaining(int n) { return new Order(id,owner,key,tier,sell,n,price,uid,definition); }
    }

    private final PlayerStore store;

    AuctionRepository(PlayerStore store) throws SQLException {
        this.store = store;
        transaction(tx -> {
            try (var sql = tx.db.createStatement()) {
                sql.execute("""
                    CREATE TABLE IF NOT EXISTS auction_orders(
                      id INTEGER PRIMARY KEY AUTOINCREMENT, owner INTEGER NOT NULL REFERENCES characters(id),
                      item_key TEXT NOT NULL, tier INTEGER NOT NULL, sell INTEGER NOT NULL,
                      remaining INTEGER NOT NULL CHECK(remaining >= 0), price INTEGER NOT NULL CHECK(price>0),
                      uid INTEGER NOT NULL, definition INTEGER NOT NULL,
                      status TEXT NOT NULL DEFAULT 'OPEN', created_at INTEGER DEFAULT(unixepoch()))
                    """);
                sql.execute("""
                    CREATE INDEX IF NOT EXISTS auction_matching
                    ON auction_orders(status,item_key,tier,sell,price,id)
                    """);
                sql.execute("CREATE INDEX IF NOT EXISTS auction_owner ON auction_orders(owner,status)");
                sql.execute("""
                    CREATE TABLE IF NOT EXISTS auction_fills(
                      id INTEGER PRIMARY KEY, maker_order INTEGER NOT NULL REFERENCES auction_orders(id),
                      taker_order INTEGER REFERENCES auction_orders(id), buyer INTEGER NOT NULL REFERENCES characters(id),
                      seller INTEGER NOT NULL REFERENCES characters(id), quantity INTEGER NOT NULL,
                      price INTEGER NOT NULL, filled_at INTEGER DEFAULT(unixepoch()))
                    """);
                // Previous 3D snapshots held both synthetic listings and real escrow.
                // Only 'mine' rows were backed by this character's items or funds.
                sql.executeUpdate("""
                    INSERT INTO auction_orders(owner,item_key,tier,sell,remaining,price,uid,definition)
                    SELECT character_id, o.value->>'key', o.value->>'tier', o.value->>'sell',
                           o.value->>'count', o.value->>'price', coalesce(o.value->>'uid',0),
                           coalesce(o.value->>'definition',0)
                    FROM character_inventory, json_each(snapshot,'$.auction.orders') o
                    WHERE o.value->>'mine'=1 ORDER BY character_id, CAST(o.key AS INTEGER)
                    """);
                sql.executeUpdate("""
                    UPDATE character_inventory SET snapshot=json_remove(snapshot,'$.auction')
                    WHERE json_type(snapshot,'$.auction') IS NOT NULL
                    """);
            }
            return null;
        });
    }

    public interface Work<T> { T run(Tx tx) throws SQLException; }

    public <T> T transaction(Work<T> work) throws SQLException {
        try (var db = store.open()) {
            db.setAutoCommit(false);
            try {
                T result = work.run(new Tx(db));
                db.commit();
                return result;
            } catch (SQLException | RuntimeException e) {
                db.rollback();
                throw e;
            }
        }
    }

    public List<Order> openOrders() throws SQLException {
        return transaction(tx -> tx.query("ORDER BY id"));
    }

    public static final class Tx {
        private final Connection db;
        private Tx(Connection db) { this.db = db; }

        private List<Order> query(String clause, Object... args) throws SQLException {
            var result = new ArrayList<Order>();
            try (var query = db.prepareStatement("SELECT * FROM auction_orders WHERE status='OPEN' " + clause)) {
                for (int i=0; i<args.length; i++) query.setObject(i+1,args[i]);
                try (var rows = query.executeQuery()) {
                    while (rows.next()) result.add(new Order(rows.getInt("id"), rows.getInt("owner"),
                            rows.getString("item_key"),rows.getInt("tier"),rows.getBoolean("sell"),
                            rows.getInt("remaining"),rows.getInt("price"),rows.getLong("uid"),rows.getInt("definition")));
                }
            }
            return result;
        }

        public void checkLimit(int owner) throws SQLException {
            if (query("AND owner=? LIMIT 97",owner).size() > 96)
                throw new IllegalArgumentException("Cancel an existing order first.");
        }

        public Order find(int id) throws SQLException {
            var rows = query("AND id=?",id);
            if (rows.isEmpty()) throw new IllegalArgumentException("That listing is no longer available.");
            return rows.getFirst();
        }

        public List<Order> matches(Order o) throws SQLException {
            String priority = o.sell ? ">=? ORDER BY price DESC,id" : "<=? ORDER BY price,id";
            return query("AND owner<>? AND item_key=? AND tier=? AND sell=? AND price"+priority,
                    o.owner,o.key,o.tier,o.sell ? 0 : 1,o.price);
        }

        public Order create(Order o) throws SQLException {
            try (var add = db.prepareStatement("""
                    INSERT INTO auction_orders(owner,item_key,tier,sell,remaining,price,uid,definition)
                    VALUES(?,?,?,?,?,?,?,?) RETURNING id
                    """)) {
                add.setInt(1,o.owner);
                add.setString(2,o.key);
                add.setInt(3,o.tier);
                add.setBoolean(4,o.sell);
                add.setInt(5,o.count);
                add.setInt(6,o.price);
                add.setLong(7,o.uid);
                add.setInt(8,o.definition);
                try (var row = add.executeQuery()) {
                    row.next();
                    return new Order(row.getInt(1),o.owner,o.key,o.tier,o.sell,o.count,o.price,o.uid,o.definition);
                }
            }
        }

        public void update(Order o, boolean cancel) throws SQLException {
            try (var edit = db.prepareStatement("""
                    UPDATE auction_orders SET remaining=?,status=? WHERE id=? AND status='OPEN'
                    """)) {
                edit.setInt(1,o.count);
                edit.setString(2,cancel ? "CANCELLED" : o.count == 0 ? "FILLED" : "OPEN");
                edit.setInt(3,o.id);
                if (edit.executeUpdate()!=1) throw new SQLException("Order changed during settlement");
            }
        }

        public void fill(Order maker, Integer incoming, int actor, int n) throws SQLException {
            try (var insert = db.prepareStatement("""
                    INSERT INTO auction_fills(maker_order,taker_order,buyer,seller,quantity,price)
                    VALUES(?,?,?,?,?,?)
                    """)) {
                insert.setInt(1,maker.id);
                insert.setObject(2,incoming);
                insert.setInt(3,maker.sell ? actor : maker.owner);
                insert.setInt(4,maker.sell ? maker.owner : actor);
                insert.setInt(5,n);
                insert.setInt(6,maker.price);
                insert.executeUpdate();
            }
        }

        public String inventory(int owner) throws SQLException {
            try (var query = db.prepareStatement("SELECT snapshot FROM character_inventory WHERE character_id=?")) {
                query.setInt(1,owner);
                try (var rows = query.executeQuery()) {
                    if (!rows.next()) throw new SQLException("Missing auction owner");
                    return rows.getString(1);
                }
            }
        }

        public void save(int owner, long rev, String data) throws SQLException {
            if (!PlayerStore.saveInventory(db,owner,rev,data))
                throw new IllegalArgumentException("Inventory changed. Try again.");
        }
    }
}
