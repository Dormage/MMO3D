package com.example.mmo.persistence;

import com.google.gson.Gson;
import java.nio.file.*;
import java.sql.*;
import java.util.*;

/** One global pool. Only physical, player-crafted instances can enter it. */
public final class BlackMarket {
    private record Rule(int base_price,int min_price,int max_price,int daily_target_quantity,
                        int max_unmet_demand,double hourly_growth_rate,double oversupply_decay,
                        double velocity_decay,int[] ladder,int fallback_quantity) {}
    public record Type(String key,int tier,String group) {}
    public record Sale(Type type,String uuid,int price) {}
    public record Prize(String uuid,String key,int tier,String maker) {}
    private record Demand(double unmet,double multiplier,double velocity,int stock) {}
    private final Map<String,Rule> rules;
    private final PlayerStore store;

    BlackMarket(PlayerStore store,Statement sql) throws Exception {
        this.store=store;
        rules=new Gson().fromJson(Files.readString(Path.of("../data/black_market.json")),
                new com.google.gson.reflect.TypeToken<Map<String,Rule>>() {});
        sql.execute("""
            CREATE TABLE IF NOT EXISTS market_pricing(
                category TEXT NOT NULL,tier INTEGER NOT NULL,base INTEGER NOT NULL,
                minimum INTEGER NOT NULL,maximum INTEGER NOT NULL,daily_target INTEGER NOT NULL,
                growth REAL NOT NULL,revision INTEGER NOT NULL,PRIMARY KEY(category,tier))
            """);
        sql.execute("""
            CREATE TABLE IF NOT EXISTS market_pool(
                instance_id TEXT PRIMARY KEY REFERENCES item_instances(id),
                item_key TEXT NOT NULL,tier INTEGER NOT NULL,paid INTEGER NOT NULL,sold_ms INTEGER NOT NULL)
            """);
        sql.execute("CREATE INDEX IF NOT EXISTS market_type ON market_pool(item_key,tier)");
        sql.execute("""
            CREATE TABLE IF NOT EXISTS market_demand(
                item_key TEXT NOT NULL,tier INTEGER NOT NULL,unmet REAL NOT NULL,
                multiplier REAL NOT NULL,velocity REAL NOT NULL,updated_ms INTEGER NOT NULL,
                PRIMARY KEY(item_key,tier))
            """);
        sql.execute("""
            CREATE TABLE IF NOT EXISTS market_series(
                id INTEGER PRIMARY KEY,item_key TEXT NOT NULL,tier INTEGER NOT NULL,category TEXT NOT NULL,
                at_ms INTEGER NOT NULL,stock INTEGER NOT NULL,unmet REAL NOT NULL,multiplier REAL NOT NULL,
                updated_ms INTEGER,policy TEXT NOT NULL,paid INTEGER NOT NULL)
            """);
        sql.execute("CREATE INDEX IF NOT EXISTS market_series_type ON market_series(item_key,tier,at_ms)");
        sql.execute("CREATE INDEX IF NOT EXISTS market_payments ON market_series(at_ms) WHERE paid>0");
    }

    // Keep the demand clock and the actual rules in force at each transition.
    // Time between events is deterministic, so no polling task or periodic writes are needed.
    private static final Gson JSON=new Gson();
    private record Policy(Pricing pricing,Rule rule) {}
    private record State(long at,int stock,double unmet,double multiplier,Long updated,Policy policy) {}
    public record Sample(long at,int offer,int stock,double demand) {}
    public record Payment(long at,long gold,long marketGold,int sales) {}
    public record Trends(long start,long end,long interval,List<Sample> samples,List<Payment> payments) {}

    private void record(Connection db,Type type,Pricing p,long now,int paid) throws SQLException {
        try(var q=db.prepareStatement("""
                INSERT INTO market_series(item_key,tier,category,at_ms,stock,unmet,multiplier,updated_ms,policy,paid)
                SELECT ?1,?2,?3,?4,(SELECT count(*) FROM market_pool WHERE item_key=?1 AND tier=?2),
                       coalesce(unmet,0),coalesce(multiplier,1),updated_ms,?5,?6
                FROM (SELECT 1) LEFT JOIN market_demand ON item_key=?1 AND tier=?2""")) {
            q.setString(1,type.key);
            q.setInt(2,type.tier);
            q.setString(3,type.group);
            q.setLong(4,now);
            q.setString(5,JSON.toJson(new Policy(p,rule(type))));
            q.setInt(6,paid);
            q.executeUpdate();
        }
    }

    public void startTracking(List<Type> recipes,java.util.function.BiFunction<String,Integer,Type> resolve)
            throws SQLException {
        try(var db=store.open()) {
            db.setAutoCommit(false);
            var active=new LinkedHashSet<>(recipes);
            try(var q=db.createStatement();var rows=q.executeQuery("SELECT item_key,tier FROM market_demand")) {
                while(rows.next()) active.add(resolve.apply(rows.getString(1),rows.getInt(2)));
            }
            var prices=settings(db);
            long now=System.currentTimeMillis();
            try(var q=db.prepareStatement("""
                    SELECT policy FROM market_series WHERE item_key=? AND tier=? ORDER BY at_ms DESC,id DESC LIMIT 1""")) {
                for(var t:active) {
                    var p=prices.get(t.group+t.tier);
                    q.setString(1,t.key);
                    q.setInt(2,t.tier);
                    try(var row=q.executeQuery()) {
                        if(row.next() && row.getString(1).equals(JSON.toJson(new Policy(p,rule(t))))) continue;
                    }
                    record(db,t,p,now,0);
                }
            }
            db.commit();
        }
    }

    private static Sample sample(State s,long at) {
        var p=s.policy.pricing;
        var r=s.policy.rule;
        var d=evolve(s.unmet,s.multiplier,0,s.stock,s.updated==null?0:at-s.updated,p,r);
        return new Sample(at,price(r,d,p),s.stock,d.unmet);
    }

    public Trends trends(String key,int tier,int hours) throws SQLException {
        if(!Set.of(1,24,168,720).contains(hours)) throw new IllegalArgumentException("Invalid time range");
        try(var db=store.open()) {
            db.setAutoCommit(false);
            long end=System.currentTimeMillis();
            long start=end-hours*3600000L;
            long interval=hours*3600000L/60;
            var samples=new ArrayList<Sample>();
            var payments=new ArrayList<Payment>();
            // Include the last state before the window, then each change in order.
            try(var q=db.prepareStatement("""
                    SELECT at_ms,stock,unmet,multiplier,updated_ms,policy FROM market_series
                    WHERE item_key=?1 AND tier=?2 AND at_ms<=?4
                    AND at_ms>=coalesce((SELECT max(at_ms) FROM market_series
                        WHERE item_key=?1 AND tier=?2 AND at_ms<?3),?3)
                    ORDER BY at_ms,id""")) {
                q.setString(1,key);
                q.setInt(2,tier);
                q.setLong(3,start);
                q.setLong(4,end);
                try(var rows=q.executeQuery()) {
                    State state=null;
                    long next=start, step=interval;
                    String previous=null;
                    Policy policy=null;
                    while(rows.next()) {
                        long at=rows.getLong(1);
                        if(state==null) step=Math.max(1,(end-Math.max(start,at))/120);
                        if(state!=null) {
                            while(next<at) {
                                samples.add(sample(state,next));
                                next+=step;
                            }
                            if(at>=start) samples.add(sample(state,at));
                        }
                        String json=rows.getString(6);
                        if(!json.equals(previous)) policy=JSON.fromJson(json,Policy.class);
                        previous=json;
                        long updated=rows.getLong(5);
                        Long clock=rows.wasNull()?null:updated;
                        state=new State(at,rows.getInt(2),rows.getDouble(3),rows.getDouble(4),clock,policy);
                        if(at>=start) {
                            samples.add(sample(state,at));
                            if(next<=at) next=at+step;
                        }
                    }
                    if(state==null) throw new IllegalArgumentException("No recorded history for this item.");
                    while(next<end) {
                        samples.add(sample(state,next));
                        next+=step;
                    }
                    samples.add(sample(state,end));
                }
            }
            try(var q=db.prepareStatement("""
                    SELECT min(59,(at_ms-?1)/?2) AS bucket,
                    sum(CASE WHEN item_key=?3 AND tier=?4 THEN paid ELSE 0 END),sum(paid),
                    sum(CASE WHEN item_key=?3 AND tier=?4 THEN 1 ELSE 0 END)
                    FROM market_series WHERE paid>0 AND at_ms BETWEEN ?1 AND ?5 GROUP BY bucket ORDER BY bucket""")) {
                q.setLong(1,start);
                q.setLong(2,interval);
                q.setString(3,key);
                q.setInt(4,tier);
                q.setLong(5,end);
                try(var rows=q.executeQuery()) {
                    while(rows.next()) payments.add(new Payment(start+rows.getLong(1)*interval,
                            rows.getLong(2),rows.getLong(3),rows.getInt(4)));
                }
            }
            return new Trends(start,end,interval,samples,payments);
        }
    }

    public record Pricing(String group,int tier,int base,int min,int max,int dailyTarget,double growth,int revision) {
        String key() { return group+tier; }
    }

    private Map<String,Pricing> settings(Connection db) throws SQLException {
        var result=new TreeMap<String,Pricing>();
        rules.forEach((key,r)->result.put(key,new Pricing(key.substring(0,key.length()-1),
                Character.digit(key.charAt(key.length()-1),10),r.base_price,r.min_price,r.max_price,
                r.daily_target_quantity,r.hourly_growth_rate,0)));
        try(var q=db.createStatement();var rows=q.executeQuery("SELECT * FROM market_pricing")) {
            while(rows.next()) {
                var p=new Pricing(rows.getString("category"),rows.getInt("tier"),rows.getInt("base"),
                        rows.getInt("minimum"),rows.getInt("maximum"),rows.getInt("daily_target"),
                        rows.getDouble("growth"),rows.getInt("revision"));
                result.put(p.key(),p);
            }
        }
        return result;
    }

    public void configure(Pricing p,java.util.function.BiFunction<String,Integer,Type> resolve) throws SQLException {
        if(p.tier<1 || p.tier>6 || !rules.containsKey(p.key()))
            throw new IllegalArgumentException("Unknown equipment group or tier.");
        if(p.min<1 || p.min>p.base || p.base>p.max)
            throw new IllegalArgumentException("Prices must be positive with minimum ≤ base ≤ maximum.");
        if(p.dailyTarget<0 || !Double.isFinite(p.growth) || p.growth<0 || p.growth>1000000)
            throw new IllegalArgumentException("Use a nonnegative daily target and a growth rate from 0 to 1000000.");
        try(var db=store.open()) {
            db.setAutoCommit(false);
            // Serialize with sales before reading the previous settings or demand.
            try(var lock=db.prepareStatement("UPDATE market_pricing SET revision=revision WHERE category=? AND tier=?")) {
                lock.setString(1,p.group);
                lock.setInt(2,p.tier);
                lock.executeUpdate();
            }
            var old=settings(db).get(p.key());
            if(p.revision!=old.revision)
                throw new IllegalArgumentException("This rule changed. Reload the rule before saving.");
            if(p.dailyTarget!=old.dailyTarget || p.growth!=old.growth) {
                // Credit elapsed time under the previous rate. Never reprice past demand.
                long now=System.currentTimeMillis();
                var types=new ArrayList<Type>();
                try(var q=db.prepareStatement("SELECT item_key FROM market_demand WHERE tier=?")) {
                    q.setInt(1,p.tier);
                    try(var rows=q.executeQuery()) {
                        while(rows.next()) {
                            var type=resolve.apply(rows.getString(1),p.tier);
                            if(type.group.equals(p.group)) types.add(type);
                        }
                    }
                }
                try(var q=db.prepareStatement("""
                        UPDATE market_demand SET unmet=?,multiplier=?,velocity=?,updated_ms=?
                        WHERE item_key=? AND tier=?""")) {
                    for(var type:types) {
                        var d=demand(db,type,now,old);
                        q.setDouble(1,d.unmet);
                        q.setDouble(2,d.multiplier);
                        q.setDouble(3,d.velocity);
                        q.setLong(4,now);
                        q.setString(5,type.key);
                        q.setInt(6,p.tier);
                        q.executeUpdate();
                    }
                }
            }
            try(var q=db.prepareStatement("""
                    INSERT OR REPLACE INTO market_pricing
                    (category,tier,base,minimum,maximum,daily_target,growth,revision) VALUES(?,?,?,?,?,?,?,?)""")) {
                q.setString(1,p.group);
                q.setInt(2,p.tier);
                q.setInt(3,p.base);
                q.setInt(4,p.min);
                q.setInt(5,p.max);
                q.setInt(6,p.dailyTarget);
                q.setDouble(7,p.growth);
                q.setInt(8,p.revision+1);
                q.executeUpdate();
            }
            long changed=System.currentTimeMillis();
            try(var q=db.prepareStatement("SELECT DISTINCT item_key FROM market_series WHERE category=? AND tier=?")) {
                q.setString(1,p.group);
                q.setInt(2,p.tier);
                var keys=new ArrayList<String>();
                try(var rows=q.executeQuery()) { while(rows.next()) keys.add(rows.getString(1)); }
                var current=settings(db).get(p.key());
                for(String key:keys) record(db,new Type(key,p.tier,p.group),current,changed,0);
            }
            db.commit();
        }
    }

    private Rule rule(Type type) { return rules.get(type.group+type.tier); }

    private Demand demand(Connection db,Type type,long now,Pricing p) throws SQLException {
        var r=rule(type);
        try(var q=db.prepareStatement("""
                SELECT unmet,multiplier,velocity,updated_ms,
                    (SELECT count(*) FROM market_pool WHERE item_key=?1 AND tier=?2)
                FROM market_demand WHERE item_key=?1 AND tier=?2""")) {
            q.setString(1,type.key);
            q.setInt(2,type.tier);
            try(var row=q.executeQuery()) {
                if(!row.next()) return new Demand(0,1,0,0);
                return evolve(row.getDouble(1),row.getDouble(2),row.getDouble(3),row.getInt(5),
                        now-row.getLong(4),p,r);
            }
        }
    }

    private static Demand evolve(double unmet,double multiplier,double velocity,int stock,long elapsed,Pricing p,Rule r) {
        double hours=Math.max(0,elapsed)/3600000.0;
        double growth=hours*p.dailyTarget/24.0*p.growth;
        double decay=Math.pow(r.velocity_decay,hours);
        return new Demand(Math.min(r.max_unmet_demand,unmet+growth),
                1-(1-multiplier)*decay,velocity*decay,stock);
    }

    private static int price(Rule r,Demand d,Pricing p) {
        int stock=d.stock, step=0;
        while(step<r.ladder.length && stock>=r.ladder[step]) stock-=r.ladder[step++];
        double factor=step==r.ladder.length ? 0.1 : 1-0.2*step;
        double pressure=0.5+0.5*d.unmet/r.max_unmet_demand;
        int offer=(int)(p.base*Math.max(0.1,d.multiplier)*pressure*factor);
        return Math.clamp(offer,p.min,p.max);
    }

    public Map<String,Integer> quotes(Map<String,Type> slots) throws SQLException {
        var result=new HashMap<String,Integer>();
        try(var db=store.open()) {
            long now=System.currentTimeMillis();
            db.setAutoCommit(false);
            var settings=settings(db);
            for(var e:slots.entrySet()) {
                var type=e.getValue();
                var p=settings.get(type.group+type.tier);
                result.put(e.getKey(),price(rule(type),demand(db,type,now,p),p));
            }
        }
        return result;
    }

    // Inventory CAS has already acquired the SQLite write lock. A stale price rolls everything back.
    void accept(Connection db,Sale sale) throws SQLException {
        long now=System.currentTimeMillis();
        Type type=sale.type;
        var r=rule(type);
        var p=settings(db).get(type.group+type.tier);
        var d=demand(db,type,now,p);
        if(price(rule(type),d,p)!=sale.price) throw new IllegalArgumentException("Offer changed. Review the new price.");
        try(var q=db.prepareStatement("""
                INSERT INTO market_pool SELECT id,item_key,tier,?,? FROM item_instances
                WHERE id=? AND item_key=? AND tier=? AND owner_id IS NULL""")) {
            q.setInt(1,sale.price);
            q.setLong(2,now);
            q.setString(3,sale.uuid);
            q.setString(4,type.key);
            q.setInt(5,type.tier);
            if(q.executeUpdate()!=1) throw new SQLException("Missing market item");
        }
        try(var q=db.prepareStatement("INSERT OR REPLACE INTO market_demand VALUES(?,?,?,?,?,?)")) {
            q.setString(1,type.key);
            q.setInt(2,type.tier);
            q.setDouble(3,Math.max(0,d.unmet-1));
            q.setDouble(4,d.multiplier*Math.pow(r.oversupply_decay,Math.max(0,1-d.unmet)));
            q.setDouble(5,0.7*d.velocity+0.3);
            q.setLong(6,now);
            q.executeUpdate();
        }
        record(db,type,p,now,sale.price);
    }

    public record Quote(Type type,int offer,int stock,double demand,int cap,int dailyTarget,int floor,int ceiling) {}
    public record Listing(String uuid,String key,int tier,String maker,Integer paid,long changed,boolean pooled) {}
    public record Dashboard(List<Quote> prices,List<Listing> items,boolean more,long paid,Collection<Pricing> settings) {}
    public record Event(long sequence,long time,String reason,Integer character,String username) {}
    public record History(String uuid,String key,int tier,String maker,Integer owner,boolean pooled,List<Event> events) {}

    /** A single SQLite snapshot keeps quotes and stock consistent during simultaneous sales. */
    public Dashboard dashboard(List<Type> recipes,java.util.function.BiFunction<String,Integer,Type> resolve,
                               boolean all,String search,int offset) throws SQLException {
        if(offset<0 || search.length()>100) throw new IllegalArgumentException("Invalid market filter");
        try(var db=store.open()) {
            db.setAutoCommit(false);
            long now=System.currentTimeMillis();
            var types=new LinkedHashSet<>(recipes);
            try(var q=db.createStatement();var rows=q.executeQuery("SELECT item_key,tier FROM market_demand")) {
                while(rows.next()) types.add(resolve.apply(rows.getString(1),rows.getInt(2)));
            }
            var settings=settings(db);
            var prices=new ArrayList<Quote>();
            for(var type:types) {
                var p=settings.get(type.group+type.tier);
                var d=demand(db,type,now,p);
                var r=rule(type);
                prices.add(new Quote(type,price(rule(type),d,p),d.stock,d.unmet,r.max_unmet_demand,
                        p.dailyTarget,p.min,p.max));
            }
            long paid;
            try(var q=db.createStatement();var rows=q.executeQuery("SELECT coalesce(sum(paid),0) FROM market_pool")) {
                rows.next();
                paid=rows.getLong(1);
            }
            // Pre-pool town sales used the same sale reason. Only actual releases belong in the archive.
            String source=all ? """
                    FROM item_instances i LEFT JOIN market_pool p ON p.instance_id=i.id
                    WHERE (p.instance_id IS NOT NULL OR EXISTS(
                        SELECT 1 FROM item_ownership h WHERE h.instance_id=i.id AND h.reason='boss_loot'))
                    """ : " FROM market_pool p JOIN item_instances i ON i.id=p.instance_id WHERE 1=1 ";
            var items=new ArrayList<Listing>();
            String fields="""
                    SELECT i.id,i.item_key,i.tier,i.crafted_by,p.paid,
                    coalesce(p.sold_ms,(SELECT max(changed_ms) FROM item_ownership h
                       WHERE h.instance_id=i.id AND h.reason='boss_loot')) AS changed
                    """;
            try(var q=db.prepareStatement(fields+source+"""
                    AND instr(lower(i.id||' '||replace(i.item_key,'_',' ')||' t'||i.tier||' '||i.crafted_by),lower(?))>0
                    ORDER BY changed DESC,i.id LIMIT 51 OFFSET ?""")) {
                q.setString(1,search.strip().replace('_',' '));
                q.setInt(2,offset);
                try(var rows=q.executeQuery()) {
                    while(rows.next()) {
                        var price=(Integer)rows.getObject(5);
                        items.add(new Listing(rows.getString(1),rows.getString(2),rows.getInt(3),
                                rows.getString(4),price,rows.getLong(6),price!=null));
                    }
                }
            }
            boolean more=items.size()>50;
            if(more) items.removeLast();
            return new Dashboard(prices,items,more,paid,settings.values());
        }
    }

    public History history(String uuid) throws SQLException {
        try(var db=store.open();var q=db.prepareStatement("""
                SELECT i.item_key,i.tier,i.crafted_by,i.owner_id,p.instance_id,
                       h.sequence,h.changed_ms,h.reason,h.character_id,h.username
                FROM item_instances i JOIN item_ownership h ON h.instance_id=i.id
                LEFT JOIN market_pool p ON p.instance_id=i.id
                WHERE i.id=? ORDER BY h.sequence""")) {
            q.setString(1,uuid);
            try(var rows=q.executeQuery()) {
                if(!rows.next()) return null;
                var events=new ArrayList<Event>();
                var history=new History(uuid,rows.getString(1),rows.getInt(2),rows.getString(3),
                        (Integer)rows.getObject(4),rows.getString(5)!=null,events);
                do {
                    events.add(new Event(rows.getLong(6),rows.getLong(7),rows.getString(8),
                            (Integer)rows.getObject(9),rows.getString(10)));
                } while(rows.next());
                return history;
            }
        }
    }

    public Prize draw() throws SQLException {
        try(var db=store.open();var q=db.createStatement();var row=q.executeQuery("""
                SELECT id,item_key,tier,crafted_by FROM item_instances WHERE id=(
                    SELECT instance_id FROM market_pool ORDER BY random() LIMIT 1)
                AND owner_id IS NULL""")) {
            return row.next()?new Prize(row.getString(1),row.getString(2),row.getInt(3),row.getString(4)):null;
        }
    }

    static void claim(Connection db,String uuid,int id,long now) throws SQLException {
        // A release changes only the stock. Preserve the original demand clock.
        try(var q=db.prepareStatement("""
                INSERT INTO market_series(item_key,tier,category,at_ms,stock,unmet,multiplier,updated_ms,policy,paid)
                SELECT s.item_key,s.tier,s.category,?,s.stock-1,s.unmet,s.multiplier,s.updated_ms,s.policy,0
                FROM market_pool p JOIN market_series s ON p.item_key=s.item_key AND p.tier=s.tier
                WHERE p.instance_id=? ORDER BY s.at_ms DESC,s.id DESC LIMIT 1""")) {
            q.setLong(1,now);
            q.setString(2,uuid);
            q.executeUpdate();
        }
        try(var q=db.prepareStatement("DELETE FROM market_pool WHERE instance_id=?")) {
            q.setString(1,uuid);
            if(q.executeUpdate()!=1) throw new SQLException("Market item already claimed");
        }
        ItemHistory.transfer(db,uuid,null,id,"boss_loot",now);
    }
}
