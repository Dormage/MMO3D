package com.example.mmo.game;

import com.example.mmo.application.InventoryService;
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
        world = new World(Map.of("town",map));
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
        System.out.println("Shared auctions, priority, offline delivery, refunds, full bags and migration passed");
    }

    public static void main(String[] args) throws Exception {
        var path = Files.createTempDirectory(Path.of("build"),"auction-").resolve("db.sqlite");
        try { new AuctionTest(path).run(); }
        finally { Files.deleteIfExists(path); Files.delete(path.getParent()); }
    }
}
