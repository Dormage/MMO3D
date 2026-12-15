package com.example.mmo.persistence;

import com.example.mmo.game.MovementState.Location;
import com.example.mmo.game.navigation.NavigationMap.Point;
import com.example.mmo.security.PasswordHasher;
import java.nio.file.*;
import java.sql.*;
import java.util.*;

public final class PlayerStore {
    private final String url;
    public final AuctionRepository auction;
    public record Hero(int id, String name, String region, Location location) {}

    public PlayerStore(Path file) throws Exception {
        Files.createDirectories(file.toAbsolutePath().getParent());
        url = "jdbc:sqlite:" + file.toAbsolutePath();
        try (var db = open(); var sql = db.createStatement()) {
            sql.execute("PRAGMA journal_mode=WAL");
            sql.execute("""
                CREATE TABLE IF NOT EXISTS accounts(
                  id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE, password TEXT NOT NULL)
                """);
            sql.execute("""
                CREATE TABLE IF NOT EXISTS characters(
                  id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts(id),
                  name TEXT NOT NULL COLLATE NOCASE, region TEXT NOT NULL,
                  x INTEGER, z INTEGER, height INTEGER, end_x INTEGER, end_z INTEGER, end_height INTEGER,
                  progress INTEGER, UNIQUE(account_id,name))
                """);
            sql.execute("""
                CREATE TABLE IF NOT EXISTS character_combat(
                  character_id INTEGER PRIMARY KEY REFERENCES characters(id), state TEXT NOT NULL)
                """);
            sql.execute("""
                CREATE TABLE IF NOT EXISTS character_inventory(
                  character_id INTEGER PRIMARY KEY REFERENCES characters(id),
                  revision INTEGER NOT NULL, snapshot TEXT NOT NULL)
                """);
        }
        auction = new AuctionRepository(this);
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
        try (var db = open()) { return saveInventory(db,id,revision,snapshot); }
    }

    static boolean saveInventory(Connection db, int id, long revision, String snapshot) throws SQLException {
        try (var save = db.prepareStatement("""
                UPDATE character_inventory SET revision=revision+1,snapshot=?
                WHERE character_id=? AND revision=?
                """)) {
            save.setString(1, snapshot);
            save.setInt(2, id);
            save.setLong(3, revision);
            return save.executeUpdate() == 1;
        }
    }

    Connection open() throws SQLException {
        var db = DriverManager.getConnection(url);
        try (var sql = db.createStatement()) { sql.execute("PRAGMA foreign_keys=ON"); }
        return db;
    }

    public static boolean validName(String name) { return name.matches("[A-Za-z0-9_]{3,24}"); }

    public long authenticate(String user, String password, boolean register) throws SQLException {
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
                    insert(db, id, user, "town");
                    db.commit();
                    return id;
                }
            }
        }
    }

    private boolean insert(Connection db, long account, String name, String region) throws SQLException {
        try (var add = db.prepareStatement(
                "INSERT OR IGNORE INTO characters(account_id,name,region) VALUES(?,?,?)")) {
            add.setLong(1, account);
            add.setString(2, name);
            add.setString(3, region);
            return add.executeUpdate() == 1;
        }
    }

    public boolean create(long account, String name, String region) throws SQLException {
        if (!validName(name) || !Set.of("town","wetlands").contains(region) || list(account).size() >= 8)
            return false;
        try (var db = open()) { return insert(db, account, name, region); }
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
                    heroes.add(new Hero(rows.getInt("id"), rows.getString("name"), rows.getString("region"), location));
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
