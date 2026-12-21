package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.network.*;
import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.protocol.*;
import com.example.mmo.server.event.*;
import com.google.gson.*;
import org.java_websocket.client.WebSocketClient;
import org.java_websocket.handshake.ServerHandshake;
import java.net.*;
import java.net.http.*;
import com.example.mmo.server.LocalAdminServer;
import java.nio.*;
import java.nio.file.*;
import java.sql.DriverManager;
import java.util.*;
import java.util.concurrent.*;
import static com.example.mmo.protocol.MessageType.*;
import static java.nio.charset.StandardCharsets.UTF_8;

/** Two real connections. Only initial loadouts and travel between sessions are fixtures. */
public final class MarketMultiplayerTest {
    static void check(boolean ok,String message) {
        if(!ok) throw new AssertionError(message);
    }

    static final class Client extends WebSocketClient implements AutoCloseable {
        final BlockingQueue<Packet> replies=new LinkedBlockingQueue<>();
        final CompletableFuture<Integer> prismarch=new CompletableFuture<>();
        int seq;
        JsonObject bag;
        Client(int port,int id,String name) throws Exception {
            super(URI.create("ws://127.0.0.1:"+port));
            check(connectBlocking(4,TimeUnit.SECONDS),"Connection failed");
            var login=ByteBuffer.allocate(128);
            PacketEncoder.writeString(login,name);
            PacketEncoder.writeString(login,"arena_test");
            sendPacket(LOGIN_REQUEST,Arrays.copyOf(login.array(),login.position()));
            await(CHARACTER_LIST);
            sendPacket(ENTER_WORLD_REQUEST,ByteBuffer.allocate(4).putInt(id).array());
            await(ZONE_UPDATE);
            inventory(null);
        }
        public void onOpen(ServerHandshake handshake) {}
        public void onError(Exception e) { e.printStackTrace(); }
        public void onClose(int code,String reason,boolean remote) {}
        public void onMessage(String text) {}
        public void onMessage(ByteBuffer body) {
            var bytes=new byte[body.remaining()];
            body.get(bytes);
            var p=new PacketDecoder().decode(bytes);
            switch(p.header().messageType()) {
                case MONSTER_SNAPSHOT -> {
                    if(prismarch.isDone()) return;
                    var data=ByteBuffer.wrap(p.payload());
                    data.getLong();
                    for(int n=Short.toUnsignedInt(data.getShort());n>0;n--) {
                        int id=data.getInt();
                        data.position(data.position()+16);
                        if(PacketDecoder.readString(data).equals("prismarch")) prismarch.complete(id);
                    }
                }
                case CHARACTER_LIST,ZONE_UPDATE,INVENTORY_UPDATE,ERROR -> replies.add(p);
                default -> {}
            }
        }
        void sendPacket(MessageType type,byte[] body) {
            send(new PacketEncoder().encode(Packet.create(++seq,type,body)));
        }
        byte[] await(MessageType type) throws Exception {
            while(true) {
                var p=replies.poll(5,TimeUnit.SECONDS);
                check(p!=null,"Missing "+type+" #"+seq);
                check(p.header().messageType()!=ERROR,"Protocol error");
                if(p.header().messageType()==type && p.header().sequence()==seq) return p.payload();
            }
        }
        String inventory(String action,Object... fields) throws Exception {
            var cmd=new HashMap<String,Object>();
            if(action!=null) {
                cmd.put("rev",bag.get("rev"));
                cmd.put("action",action);
                for(int n=0;n<fields.length;n+=2) cmd.put((String)fields[n],fields[n+1]);
            }
            sendPacket(INVENTORY_REQUEST,action==null?new byte[0]:new Gson().toJson(cmd).getBytes(UTF_8));
            var reply=JsonParser.parseString(new String(await(INVENTORY_UPDATE),UTF_8)).getAsJsonObject();
            bag=reply.getAsJsonObject("state");
            return reply.get("message").getAsString();
        }
        void act(String action,Object... fields) throws Exception {
            var error=inventory(action,fields);
            check(error.isEmpty(),action+" failed: "+error);
        }
        String gloves(String maker) {
            for(var e:bag.getAsJsonObject("slots").entrySet()) {
                var item=e.getValue().getAsJsonObject();
                if(item.has("craftedBy") && maker.equals(item.get("craftedBy").getAsString())
                        && item.get("key").getAsString().equals("gloves")) return e.getKey();
            }
            throw new AssertionError("Missing gloves by "+maker);
        }
        JsonObject item(String src) { return bag.getAsJsonObject("slots").getAsJsonObject(src); }
        int quote(String src) throws Exception {
            act("market_quotes");
            return bag.getAsJsonObject("marketQuotes").get(src).getAsInt();
        }
        long gold() { return bag.get("gold").getAsLong(); }
        String sell(String src,int price) throws Exception {
            return inventory("sell","src",src,"uid",item(src).get("uid"),"price",price,"station",101);
        }
        void logout() throws Exception {
            sendPacket(SIGN_OUT,new byte[0]);
            for(int i=0;i<100 && !isClosed();i++) Thread.sleep(20);
            check(isClosed(),"Sign out timed out");
        }
    }

    static JsonObject get(LocalAdminServer admin,String path) throws Exception {
        try(var client=HttpClient.newHttpClient()) {
            var uri=URI.create("http://127.0.0.1:"+admin.port()+"/api/market"+path);
            var reply=client.send(HttpRequest.newBuilder(uri).GET().build(),HttpResponse.BodyHandlers.ofString());
            check(reply.statusCode()==200,"Market dashboard failed "+reply.body());
            return JsonParser.parseString(reply.body()).getAsJsonObject();
        }
    }

    static void configure(LocalAdminServer admin,JsonObject rule,int expected) throws Exception {
        try(var client=HttpClient.newHttpClient()) {
            var uri=URI.create("http://127.0.0.1:"+admin.port()+"/api/market/pricing");
            var request=HttpRequest.newBuilder(uri).header("Content-Type","application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(rule.toString())).build();
            var response=client.send(request,HttpResponse.BodyHandlers.ofString());
            check(response.statusCode()==expected,"Unexpected pricing reply "+response.body());
        }
    }

    public static void main(String[] args) throws Exception {
        var path=Files.createTempDirectory(Path.of("build"),"market-net-").resolve("market.sqlite");
        var db=new PlayerStore(path);
        var maps=new HashMap<String,NavigationMap>();
        for(String region:Regions.ALL) maps.put(region,NavigationMap.load(Path.of("maps",region+".nav")));
        var world=new World(maps);
        var metrics=new EventMetricsService();
        var loop=new GameLoop(new ServerEventContext(world,metrics));
        var dispatcher=new MovementDispatcher(loop,world,db);
        loop.addTickListener(dispatcher);
        var server=new GameWebSocketServer(new InetSocketAddress("127.0.0.1",0),new ConnectionRegistry(),
                dispatcher,new PacketDecoder(),new PacketEncoder());
        var town=maps.get("town");
        var camp=maps.get("ruins2");
        var bench=town.point(town.nearest(world.npcs("town").service(102),2300,500));
        var market=camp.point(camp.nearest(world.npcs("ruins2").service(101),2300,500));
        int a=db.list(db.authenticate("Smithy","arena_test",true)).getFirst().id();
        int b=db.list(db.authenticate("Slayer","arena_test",true)).getFirst().id();
        db.travel(a,"town","town",bench);
        db.travel(b,"town","town",bench);
        var kit=new InventoryService.Bag();
        for(String key:List.of("longsword","plate_helmet","plate_chestplate","leather_pants","plate_boots",
                "ashen_oath_ring","stormglass_amulet"))
            kit.slots.put(InventoryService.GEAR.getAsJsonObject(key).get("slot").getAsString(),kit.mint(key,6,1));
        var materials=List.of("seasoned_wood","smelted_metal","knowledge_fragment");
        var smith=new InventoryService.Bag();
        for(int i=0;i<materials.size();i++) {
            kit.slots.put(""+i,kit.mint(materials.get(i),2,6));
            smith.slots.put(""+i,smith.mint(materials.get(i),2,6));
        }
        smith.slots.put("9",smith.mint("wood_log",1,2));
        smith.slots.put("main_hand",smith.mint("arming_sword",1,1));
        db.inventory(a,new Gson().toJson(smith));
        db.inventory(b,new Gson().toJson(kit));
        try(var admin=new LocalAdminServer(dispatcher,db,metrics,path,19345)) {
            admin.start();
            server.startAndWait();
            loop.start();
            int port=server.getPort();
            String uuid;
            try(var maker=new Client(port,a,"Smithy");var hunter=new Client(port,b,"Slayer")) {
                maker.act("craft","station",102,"offer","gloves_t2");
                hunter.act("craft","station",102,"offer","gloves_t2");
                uuid=maker.item(maker.gloves("Smithy")).get("instanceId").getAsString();
                check(!hunter.item(hunter.gloves("Slayer")).get("instanceId").getAsString().equals(uuid),"Shared UUID");
                maker.logout();
                hunter.logout();
            }
            db.travel(a,"town","ruins2",market);
            db.travel(b,"town","ruins2",market);
            try(var maker=new Client(port,a,"Smithy")) {
                var src=maker.gloves("Smithy");
                long beforeSale=maker.gold();
                check(maker.sell("9",50).contains("only buys gear"),"Black market took materials");
                check(maker.inventory("buy","station",101,"offer","straight_guard").contains("only buys gear"),"Black market allowed purchases");
                check(maker.gold()==beforeSale && maker.item("9").get("count").getAsInt()==2,"Rejected trade mutated bag");
                try(var hunter=new Client(port,b,"Slayer")) {
                    var other=hunter.gloves("Slayer");
                    int ask=maker.quote(src);
                    check(ask==60 && hunter.quote(other)==ask,"Inconsistent initial quotes");
                    var rules=get(admin,"").getAsJsonArray("settings");
                    check(rules.size()==18,"Missing pricing categories");
                    var rule=rules.asList().stream().map(JsonElement::getAsJsonObject)
                            .filter(r->r.get("group").getAsString().equals("armor") && r.get("tier").getAsInt()==2)
                            .findFirst().orElseThrow().deepCopy();
                    rule.addProperty("min",160);
                    configure(admin,rule,400);
                    rule.addProperty("base",180);
                    rule.addProperty("min",35);
                    rule.addProperty("max",250);
                    rule.addProperty("dailyTarget",40);
                    rule.addProperty("growth",0.125);
                    configure(admin,rule,200);
                    configure(admin,rule,400);
                    check(maker.sell(src,ask).contains("changed"),"Pre-edit offer accepted");
                    ask=maker.quote(src);
                    check(ask==90 && hunter.quote(other)==ask,"Pricing not live on both connections");
                    var reopened=new PlayerStore(path);
                    var prices=reopened.market.quotes(Map.of("a",InventoryService.marketType("gloves",2),
                            "b",InventoryService.marketType("pickaxe",2)));
                    check(prices.get("a")==90 && prices.get("b")==100,"Pricing did not persist or affected another group");
                    long gold=maker.gold(), balance=hunter.gold();
                    check(maker.sell(src,ask).isEmpty() && maker.gold()==gold+ask,"Sale payout");
                    check(hunter.sell(other,ask).contains("changed") && hunter.gold()==balance,"Stale quote paid");
                    check(hunter.quote(other)==45 && db.market.draw().uuid().equals(uuid),"Market refresh");
                    var dashboard=get(admin,"?search=Smithy");
                    var listing=dashboard.getAsJsonArray("items").get(0).getAsJsonObject();
                    check(listing.get("uuid").getAsString().equals(uuid) && listing.get("paid").getAsInt()==ask
                            && dashboard.get("paid").getAsInt()==ask,"Pool sale missing");
                    var quote=dashboard.getAsJsonArray("prices").asList().stream().map(JsonElement::getAsJsonObject)
                            .filter(q->q.getAsJsonObject("type").get("key").getAsString().equals("gloves")
                                    && q.getAsJsonObject("type").get("tier").getAsInt()==2)
                            .findFirst().orElseThrow();
                    check(quote.get("stock").getAsInt()==1 && quote.get("offer").getAsInt()==hunter.quote(other)
                            && quote.get("cap").getAsInt()==125 && quote.get("demand").getAsDouble()<1,"Price mismatch");
                    check(quote.get("dailyTarget").getAsInt()==40 && quote.get("floor").getAsInt()==35
                            && quote.get("ceiling").getAsInt()==250,"Edited constraints missing");
                    rule.addProperty("revision",1);
                    rule.addProperty("growth",0);
                    configure(admin,rule,200);
                    check(hunter.quote(other)==45,"Demand edit reset sale pressure");
                    check(get(admin,"/history?id="+uuid).get("pooled").getAsBoolean(),"Missing pool status");
                    System.out.println("Shared quotes 60 -> 90 -> 45, stale sale rejected, sold "+uuid);
                    hunter.logout();
                }
                var boss=dispatcher.dashboardMonsters().stream().filter(m->"island".equals(m.get("region"))
                        && "prismarch".equals(m.get("species"))).findFirst().orElseThrow();
                int target=(int)boss.get("entity_id");
                var point=new NavigationMap.Point((int)Math.round((double)boss.get("x")*1000),
                        (int)Math.round((double)boss.get("z")*1000),(int)Math.round((double)boss.get("height")*1000));
                db.travel(b,"ruins2","island",point);
                try(var hunter=new Client(port,b,"Slayer")) {
                    check(hunter.prismarch.get(5,TimeUnit.SECONDS)==target,"Unexpected boss snapshot");
                    hunter.sendPacket(ATTACK_TARGET_REQUEST,ByteBuffer.allocate(4).putInt(target).array());
                    // The kill must publish loot without requesting a fresh inventory.
                    long until=System.nanoTime()+TimeUnit.SECONDS.toNanos(30);
                    while(System.nanoTime()<until) {
                        var update=hunter.replies.poll(1,TimeUnit.SECONDS);
                        if(update==null || update.header().messageType()!=INVENTORY_UPDATE) continue;
                        hunter.bag=JsonParser.parseString(new String(update.payload(),UTF_8))
                                .getAsJsonObject().getAsJsonObject("state");
                        if(hunter.bag.getAsJsonObject("drops").size()>0) break;
                    }
                    var drops=hunter.bag.getAsJsonObject("drops");
                    check(drops.entrySet().stream().map(e->e.getValue().getAsJsonObject().getAsJsonObject("item"))
                            .filter(item->item!=null && item.has("instanceId"))
                            .filter(item->uuid.equals(item.get("instanceId").getAsString())
                                    && "Smithy".equals(item.get("craftedBy").getAsString())).count()==1,
                            "Missing or duplicated boss prize: "+drops);
                    hunter.act("pickup_nearby");
                    check(hunter.item(hunter.gloves("Smithy")).get("instanceId").getAsString().equals(uuid),"Wrong gear");
                    hunter.gloves("Slayer");
                    maker.act(null);
                    check(!maker.bag.toString().contains(uuid) && db.market.draw()==null,"Duplicate prize");
                    hunter.logout();
                }
                db.travel(b,"island","ruins2",market);
                try(var hunter=new Client(port,b,"Slayer")) {
                    var recovered=hunter.gloves("Smithy");
                    check(hunter.item(recovered).get("instanceId").getAsString().equals(uuid),"UUID lost on login");
                    check(hunter.quote(recovered)==45,"Pricing lost after loot");
                    hunter.logout();
                }
                maker.logout();
            }
            try(var conn=DriverManager.getConnection("jdbc:sqlite:"+path);
                var q=conn.prepareStatement("SELECT owner_id,crafted_by,reason,username FROM item_instances JOIN item_ownership ON id=instance_id WHERE id=? ORDER BY sequence")) {
                q.setString(1,uuid);
                try(var rows=q.executeQuery()) {
                    for(String event:List.of("craft:Smithy","black_market_sale:null","boss_loot:Slayer"))
                        check(rows.next() && rows.getInt(1)==b && rows.getString(2).equals("Smithy")
                                && event.equals(rows.getString(3)+":"+rows.getString(4)),"Ledger mismatch "+event);
                    check(!rows.next(),"Duplicate history");
                }
            }
            check(get(admin,"").getAsJsonArray("items").isEmpty(),"Dashboard still shows dropped gear");
            check(get(admin,"?scope=all&search="+uuid).getAsJsonArray("items").size()==1,"Missing release");
            var history=get(admin,"/history?id="+uuid);
            check(history.get("owner").getAsInt()==b && history.get("maker").getAsString().equals("Smithy")
                    && history.getAsJsonArray("events").size()==3,"Missing dashboard history");
            for(int hours:List.of(1,24,168,720)) {
                var chart=get(admin,"/trends?key=gloves&tier=2&hours="+hours);
                var points=chart.getAsJsonArray("samples").asList();
                var offers=points.stream().map(v->v.getAsJsonObject().get("offer").getAsInt()).distinct().toList();
                check(offers.equals(List.of(60,90,45)),"Price history changed "+offers);
                check(points.stream().anyMatch(v->v.getAsJsonObject().get("stock").getAsInt()==1)
                        && points.getLast().getAsJsonObject().get("stock").getAsInt()==0,"Release missing");
                var payouts=chart.getAsJsonArray("payments");
                check(payouts.size()==1 && payouts.get(0).getAsJsonObject().get("gold").getAsInt()==90
                        && payouts.get(0).getAsJsonObject().get("sales").getAsInt()==1,"Wrong gold history");
            }
            var other=get(admin,"/trends?key=pickaxe&tier=2").getAsJsonArray("payments").get(0).getAsJsonObject();
            check(other.get("gold").getAsInt()==0 && other.get("marketGold").getAsInt()==90,"Payout filter");
            var persisted=new PlayerStore(path).market.trends("gloves",2,24);
            check(persisted.payments().getFirst().gold()==90 && persisted.samples().getLast().demand()>0,
                    "Lost payout or demand history");
            System.out.println("PASS historical prices, stock, demand, payouts, filtering and persistence");
            System.out.println("PASS market dashboard, live pricing, archive and ownership history");
            System.out.println("PASS Prismarch, pickup, relogin and ledger "+uuid);
        } finally {
            server.stop(1000);
            loop.stop();
            dispatcher.shutdown();
            metrics.close();
        }
    }
}
