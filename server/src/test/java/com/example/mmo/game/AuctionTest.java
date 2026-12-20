package com.example.mmo.game;

import com.example.mmo.application.InventoryService;
import com.example.mmo.application.MarketEncounter;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import com.google.gson.*;
import java.nio.file.*;
import java.sql.DriverManager;
import java.util.*;

public final class AuctionTest {
    private static final Gson JSON = new Gson();
    private final Path file;
    private PlayerStore db;
    private final World world;

    private AuctionTest(Path file) throws Exception {
        this.file = file;
        db = new PlayerStore(file);
        var map = NavigationMap.load(Path.of("maps/town.nav"));
        world = new World(Map.of("town",map,"ruins2",NavigationMap.load(Path.of("maps/ruins2.nav"))));
        var point = map.point(map.nearest(map.services().get(104),2300,400));
        for (int id=1; id<=4; id++) {
            db.authenticate("Trader"+id,"sample",true);
            world.restore(id,"town",new MovementState.Location(point,point,0));
            var state = state(id);
            state.addProperty("gold",500);
            seed(id,state);
        }
    }

    private void seed(int id, JsonObject bag) throws Exception {
        long rev = bag.get("rev").getAsLong();
        bag.addProperty("rev",rev+1);
        check(db.saveInventory(id,rev,JSON.toJson(bag)),"seed");
    }

    private static void check(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    private JsonObject state(int id) throws Exception {
        return JsonParser.parseString(new InventoryService(id,world,db).snapshot("")).getAsJsonObject()
                .getAsJsonObject("state");
    }

    private void balance(int id, int gold, int guards) throws Exception {
        var bag = state(id);
        int held = bag.getAsJsonObject("slots").getAsJsonObject("18").get("count").getAsInt();
        check(bag.get("gold").getAsInt()==gold && held==guards,"Balance for "+id+" was "+bag.get("gold")+" / "+held);
    }

    private void send(int id, boolean ok, String action, int order, int qty, int price, boolean sell) throws Exception {
        var service = new InventoryService(id,world,db);
        var before = state(id);
        var listings = db.auction.openOrders();
        var cmd = new JsonObject();
        cmd.add("rev",before.get("rev"));
        cmd.addProperty("action","auction_"+action);
        cmd.addProperty("id",order);
        cmd.addProperty("count",qty);
        cmd.addProperty("price",price);
        cmd.addProperty("key","straight_guard");
        cmd.addProperty("tier",1);
        cmd.addProperty("sell",sell);
        cmd.addProperty("src","18");
        cmd.add("uid",before.getAsJsonObject("slots").getAsJsonObject("18").get("uid"));
        String error = service.request(JSON.toJson(cmd));
        check(ok == error.isEmpty(),cmd+" "+error);
        if (!ok) check(state(id).equals(before) && db.auction.openOrders().equals(listings),"Rejected trade mutated state");
    }

    private String craftedSlot(int id, String uuid) throws Exception {
        for (var entry : state(id).getAsJsonObject("slots").entrySet()) {
            var item = entry.getValue().getAsJsonObject();
            if (item.has("instanceId") && (uuid==null || uuid.equals(item.get("instanceId").getAsString()))) {
                check(item.get("craftedBy").getAsString().equals("Trader1"),"Lost original crafter");
                return entry.getKey();
            }
        }
        throw new AssertionError("Missing crafted item");
    }

    private void command(int id,String action,Object... fields) throws Exception {
        var cmd = new HashMap<String,Object>();
        cmd.put("rev",state(id).get("rev"));
        cmd.put("action",action);
        for (int i=0;i<fields.length;i+=2) cmd.put((String)fields[i],fields[i+1]);
        if (cmd.containsKey("src"))
            cmd.put("uid",state(id).getAsJsonObject(Integer.valueOf(1).equals(cmd.get("from")) ? "vault" : "slots").getAsJsonObject((String)cmd.get("src")).get("uid"));
        String error = new InventoryService(id,world,db).request(JSON.toJson(cmd));
        check(error.isEmpty(),action+" "+error);
    }

    private void provenance() throws Exception {
        var map = NavigationMap.load(Path.of("maps/town.nav"));
        String uuid = null;
        for (int service : new int[]{102,103,104}) {
            var point = map.point(map.nearest(map.services().get(service),2300,400));
            world.despawn(1);
            world.restore(1,"town",new MovementState.Location(point,point,0));
            if (service==102) {
                var bag=new InventoryService(1,world,db);
                for(String key:List.of("seasoned_wood","smelted_metal","knowledge_fragment"))
                    check(bag.adminGiveItem(key,2,6).isEmpty(),"Crafting fixture");
                command(1,"craft","station",102,"offer","gloves_t2","craftedBy","Fake","instanceId","fake");
                var slot = craftedSlot(1,null);
                uuid = state(1).getAsJsonObject("slots").getAsJsonObject(slot).get("instanceId").getAsString();
                UUID.fromString(uuid);
                command(1,"drop","src",slot);
                command(1,"pickup_nearby");
            } else if (service==103) {
                var slot = craftedSlot(1,uuid);
                command(1,"bank_item","bank","BANK_CITY_1","from",0,"to",1,"src",slot,"dest","44");
                db = new PlayerStore(file);
                command(1,"bank_item","bank","BANK_CITY_1","from",1,"to",0,"src","44","dest",slot);
            }
        }
        for (int i=0;i<2;i++) {
            command(1,"auction_create","src",craftedSlot(1,uuid),"key","gloves","tier",2,"price",5,"count",1,"sell",true);
            db = new PlayerStore(file);
            var order = db.auction.openOrders().getFirst();
            command(1,"auction_edit","id",order.id(),"count",1,"price",6);
            order = db.auction.openOrders().getFirst();
            check(uuid.equals(order.instanceId()) && "Trader1".equals(order.craftedBy()),"Escrow metadata");
            if (i==0) command(1,"auction_cancel","id",order.id());
            else command(2,"auction_fill","id",order.id(),"count",1);
        }
        craftedSlot(2,uuid);
        command(3,"auction_create","key","gloves","tier",2,"price",7,"count",1,"sell",false);
        command(2,"auction_fill","id",db.auction.openOrders().getFirst().id(),"count",1);
        command(1,"auction_create","key","gloves","tier",2,"price",9,"count",1,"sell",false);
        command(3,"auction_create","src",craftedSlot(3,uuid),"key","gloves","tier",2,"price",9,"count",1,"sell",true);
        db = new PlayerStore(file);
        craftedSlot(1,uuid);
        try (var conn=DriverManager.getConnection("jdbc:sqlite:"+file);
             var q=conn.prepareStatement("SELECT username FROM item_ownership WHERE instance_id=? ORDER BY sequence")) {
            q.setString(1,uuid);
            try (var rows=q.executeQuery()) {
                for (int id:new int[]{1,2,3,1})
                    check(rows.next() && ("Trader"+id).equals(rows.getString(1)),"Incorrect history");
                check(!rows.next(),"Extra handoff");
            }
        }
        check(db.market.draw()==null,"Gear entered market before sale");
        world.enableNpcs("ruins2",file.getParent());
        var camp=world.map("ruins2");
        var market=camp.point(camp.nearest(world.npcs("ruins2").service(101),2300,500));
        world.despawn(1);
        world.restore(1,"ruins2",new MovementState.Location(market,market,0));
        var src=craftedSlot(1,uuid);
        command(1,"market_quotes");
        var before=state(1);
        int price=before.getAsJsonObject("marketQuotes").get(src).getAsInt();
        check(price==60,"Initial armor T2 quote");
        var bad=Map.of("action","sell","station",101,"rev",before.get("rev"),"src",src,
                "uid",before.getAsJsonObject("slots").getAsJsonObject(src).get("uid"),"price",price+1);
        check(new InventoryService(1,world,db).request(JSON.toJson(bad)).contains("changed")
                && before.equals(state(1)) && db.market.draw()==null,"Stale quote was not rolled back");
        command(1,"sell","station",101,"src",src,"price",price);
        db=new PlayerStore(file);
        check(state(1).get("gold").getAsLong()==before.get("gold").getAsLong()+price,"Wrong payout");
        var type=new com.example.mmo.persistence.BlackMarket.Type("gloves",2,"armor");
        check(db.market.quotes(Map.of(src,type)).get(src)==30,"Oversupply did not lower offer");
        check(db.market.draw().uuid().equals(uuid),"Pool did not survive reopen");
        try (var conn=DriverManager.getConnection("jdbc:sqlite:"+file);
             var q=conn.prepareStatement("""
                     SELECT crafted_by,owner_id,reason FROM item_instances i JOIN item_ownership h ON i.id=h.instance_id
                     WHERE i.id=? ORDER BY sequence DESC LIMIT 1""")) {
            q.setString(1,uuid);
            try (var rows=q.executeQuery()) {
                check(rows.next() && "Trader1".equals(rows.getString(1)) && rows.getObject(2)==null
                        && "black_market_sale".equals(rows.getString(3)), "Market sale lost provenance");
            }
        }
        try(var conn=DriverManager.getConnection("jdbc:sqlite:"+file);var sql=conn.createStatement()) {
            sql.executeUpdate("UPDATE market_demand SET updated_ms=updated_ms-86400000");
        }
        check(db.market.quotes(Map.of(src,type)).get(src)>30,"Quote did not recover after a day");
        MarketEncounter.kill(db,world,2,"bee");
        check(db.market.draw()!=null,"Normal monster took gear");
        MarketEncounter.kill(db,world,2,"prismarch");
        check(db.market.draw()==null,"Boss did not consume gear");
        command(2,"pickup_nearby");
        craftedSlot(2,uuid);
        for(String boss:List.of("azure_dragon","prismarch","eclipse_seraph","vorrakh","veyl",
                "ossivar","rimefang","kharoz","black_dragon","vesperion"))
            MarketEncounter.kill(db,world,3,boss);
        for(var drop:state(3).getAsJsonObject("drops").entrySet()) {
            var key=drop.getValue().getAsJsonObject().getAsJsonObject("item").get("key").getAsString();
            check(Set.of("azure_scale","knowledge_essence","prism_shard","solar_thread").contains(key),"Empty pool minted gear");
        }
        try(var conn=DriverManager.getConnection("jdbc:sqlite:"+file);
            var q=conn.prepareStatement("SELECT reason,character_id FROM item_ownership WHERE instance_id=? ORDER BY sequence DESC")) {
            q.setString(1,uuid);
            try(var row=q.executeQuery()) {
                check(row.next() && row.getString(1).equals("boss_loot") && row.getInt(2)==2,"Lost boss handoff");
                check(row.next() && row.getString(1).equals("black_market_sale"),"Lost market handoff");
            }
        }
        System.out.println("Black Market quotes, rollback, persistence, boss recycling and empty pool passed");
        System.out.println("Craft, cancellation, resale, bid fill, auto-match and ownership history passed");
    }

    private void run() throws Exception {
        check(db.auction.openOrders().isEmpty(),"Sample listings leaked into shared book");
        send(1,true,"create",0,3,7,true);
        send(2,true,"create",0,2,5,true);
        send(4,true,"create",0,2,7,true);
        send(1,false,"fill",1,1,1,false);
        send(2,false,"cancel",1,1,1,false);
        send(3,false,"fill",1,4,1,false);
        db = new PlayerStore(file);
        send(3,true,"create",0,4,10,false);
        // Best ask first, then oldest equal-price ask. Unused bid gold returned.
        balance(3,476,13);
        balance(1,514,6);
        balance(2,510,7);
        balance(4,500,7);
        check(db.auction.openOrders().getFirst().count()==1,"Wrong order priority");
        send(1,true,"cancel",1,0,0,false);
        balance(1,514,7);
        send(3,true,"fill",3,2,0,false);
        send(2,false,"fill",3,1,0,false);
        balance(4,514,7);
        balance(3,462,15);
        send(3,true,"create",0,4,8,false);
        balance(3,430,15);
        db = new PlayerStore(file);
        send(1,true,"fill",5,1,0,true);
        send(2,true,"create",0,2,6,true);
        balance(3,430,18);
        balance(1,522,6);
        balance(2,526,5);
        send(3,true,"cancel",5,0,0,false);
        balance(3,438,18);
        check(db.auction.openOrders().isEmpty(),"Escrow not released");

        // A full buyer cannot receive a non-stackable item. No debit or partial commit.
        var buyer = state(3);
        var slots = buyer.getAsJsonObject("slots");
        for (int i=20; i<28; i++) {
            var item = slots.getAsJsonObject("0").deepCopy();
            item.addProperty("uid",i+100);
            slots.add(""+i,item);
        }
        buyer.addProperty("serial",128);
        seed(3,buyer);
        var seller = state(1);
        var shield = seller.getAsJsonObject("slots").remove("0").getAsJsonObject();
        var orders = JsonParser.parseString("""
            {"orders":{"7":{"key":"round_shield","tier":2,"price":4,"sell":true,"count":1,"mine":true},
                       "8":{"key":"straight_guard","tier":1,"price":10,"sell":false,"count":2,"mine":false}}}
            """).getAsJsonObject();
        var legacy = orders.getAsJsonObject("orders").getAsJsonObject("7");
        legacy.add("uid",shield.get("uid"));
        legacy.add("definition",shield.get("definition"));
        seller.add("auction",orders);
        seed(1,seller);
        db = new PlayerStore(file);
        db = new PlayerStore(file);
        check(db.auction.openOrders().size()==1,"Legacy orders were lost or duplicated");
        int listing = db.auction.openOrders().getFirst().id();
        send(3,false,"fill",listing,1,0,false);
        // Crossing a resting sale inserts a bid before testing bag space.
        // Failure must roll back that insertion as well as both inventories.
        var bidder = state(3);
        var orderBook = db.auction.openOrders();
        var bid = new JsonObject();
        bid.addProperty("action","auction_create");
        bid.addProperty("key","round_shield");
        bid.addProperty("sell",false);
        bid.addProperty("tier",2);
        bid.addProperty("price",10);
        bid.addProperty("count",1);
        bid.add("rev",bidder.get("rev"));
        var rejection = new InventoryService(3,world,db).request(JSON.toJson(bid));
        check(rejection.contains("room") && bidder.equals(state(3)) && orderBook.equals(db.auction.openOrders()),
                "Failed auto-match did not roll back");
        world.despawn(2);
        world.spawn(2,"town");
        send(2,false,"fill",listing,1,0,false);
        balance(3,438,18);
        send(1,true,"cancel",listing,0,0,false);
        check(state(1).getAsJsonObject("slots").get("0").equals(shield),"Returned the wrong instance");
        try (var conn = DriverManager.getConnection("jdbc:sqlite:"+file);
             var sql = conn.createStatement(); var rows = sql.executeQuery("SELECT count(*) FROM auction_fills")) {
            check(rows.next() && rows.getInt(1)==5,"Incorrect fill history");
        }
        var history=new PlayerStore(file).auction;
        var hour=history.history("straight_guard",1,1);
        check(hour.step()==3600 && hour.points().size()==1 && hour.points().getFirst().index()==23 &&
              hour.points().getFirst().units()==9 && hour.points().getFirst().gold()==62,
              "Partial fills, automatic matches and execution prices after restart");
        check(history.history("straight_guard",2,28).points().isEmpty() &&
              history.history("round_shield",2,7).points().isEmpty(),"Tier isolation and cancelled sales");
        try (var conn=DriverManager.getConnection("jdbc:sqlite:"+file); var sql=conn.createStatement()) {
            sql.executeUpdate("UPDATE auction_fills SET filled_at=unixepoch()-172900 WHERE id=1");
            sql.executeUpdate("UPDATE auction_fills SET filled_at=unixepoch()-864100 WHERE id=2");
        }
        check(history.history("straight_guard",1,1).points().size()==1 &&
              history.history("straight_guard",1,7).points().size()==2 &&
              history.history("straight_guard",1,28).points().size()==3,"Rolling history windows");
        System.out.println("Shared auctions, priority, offline delivery, refunds, full bags and migration passed");
    }

    private void edits() throws Exception {
        send(1,true,"create",0,4,10,true);
        send(2,false,"edit",1,2,7,true);
        send(1,false,"edit",1,10,7,true);
        send(1,true,"edit",1,3,9,true);
        balance(1,500,6);
        send(1,false,"edit",1,1,1,true);
        send(2,true,"create",0,4,5,false);
        send(2,false,"edit",3,6,100,false);
        send(2,true,"edit",3,2,6,false);
        balance(2,488,9);
        send(1,true,"edit",2,5,6,true);
        balance(1,512,4);
        balance(2,488,11);
        db=new PlayerStore(file);
        var remaining=db.auction.openOrders().getFirst();
        check(remaining.count()==3 && remaining.price()==6 && remaining.sell(),"Partial edited ask");
        send(3,true,"create",0,1,4,false);
        send(3,true,"edit",6,4,8,false);
        balance(3,474,12);
        send(3,true,"cancel",7,0,0,false);
        balance(3,482,12);
        check(db.auction.openOrders().isEmpty(),"Edited order leaked");
    }

    public static void main(String[] args) throws Exception {
        var path = Files.createTempDirectory(Path.of("build"),"auction-").resolve("db.sqlite");
        try {
            new AuctionTest(path).run();
            Files.delete(path);
            new AuctionTest(path).edits();
            Files.delete(path);
            new AuctionTest(path).provenance();
        }
        finally { Files.deleteIfExists(path); Files.delete(path.getParent()); }
    }
}
