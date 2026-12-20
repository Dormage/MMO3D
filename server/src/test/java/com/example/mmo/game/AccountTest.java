package com.example.mmo.game;

import com.example.mmo.application.MovementDispatcher;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.network.*;
import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.protocol.*;
import com.example.mmo.server.event.ServerEventContext;
import java.nio.*;
import java.nio.file.*;
import java.util.*;

public final class AccountTest {
    private static class Client implements ClientConnection {
        final UUID key = UUID.randomUUID();
        SessionState state = SessionState.CONNECTED;
        long account;
        String username, name;
        Packet last;
        com.google.gson.JsonObject arena, social;
        Set<Integer> people=new HashSet<>();
        int target;
        boolean closed;
        final List<String> messages=new ArrayList<>();
        public void send(Packet packet) {
            last = packet;
            var kind=packet.header().messageType();
            if(kind==MessageType.SOCIAL_UPDATE)
                social=com.google.gson.JsonParser.parseString(new String(packet.payload())).getAsJsonObject();
            if(kind==MessageType.ARENA_UPDATE)
                arena=com.google.gson.JsonParser.parseString(new String(packet.payload())).getAsJsonObject();
            if(kind==MessageType.ENTER_WORLD_SNAPSHOT && arena!=null) {
                var in=ByteBuffer.wrap(packet.payload());
                in.position(15);
                people.clear();
                while(in.hasRemaining()) { people.add(in.getInt()); in.position(in.position()+13); }
            }
            if(kind==MessageType.COMBAT_UPDATE && arena!=null && arena.has("a")) {
                var frame=com.google.gson.JsonParser.parseString(new String(packet.payload())).getAsJsonObject();
                var hero=frame.getAsJsonObject("heroes").getAsJsonObject(arena.get("a").getAsString());
                if(hero!=null)target=hero.get("target").getAsInt();
            }
            if (packet.header().messageType()==MessageType.CHAT_MESSAGE)
                messages.add(new String(packet.payload(),java.nio.charset.StandardCharsets.UTF_8));
        }
        public void disconnect() { closed = true; }
        public UUID getConnectionId() { return key; }
        public long getAccountId() { return account; }
        public void setAccountId(long id) { account = id; }
        public SessionState getSessionState() { return state; }
        public void setSessionState(SessionState s) { state = s; }
        public String getUsername() { return username; }
        public void setUsername(String value) { username = value; }
        public String getCharacterName() { return name; }
        public void setCharacterName(String value) { name = value; }
    }

    private final World world;
    private final GameLoop loop;
    private final PlayerStore store;
    private final MovementDispatcher dispatcher;

    AccountTest(Path file, Map<String, NavigationMap> maps) throws Exception {
        world = new World(maps);
        loop = new GameLoop(new ServerEventContext(world));
        store = new PlayerStore(file);
        dispatcher = new MovementDispatcher(loop, world, store);
        loop.addTickListener(dispatcher);
    }

    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    private void send(Client c, MessageType type, ByteBuffer body) {
        dispatcher.dispatch(c, Packet.create(1, type, Arrays.copyOf(body.array(), body.position())));
        loop.tick();
    }

    private Client login(String name, String password, boolean register, boolean success) throws Exception {
        var c = new Client();
        var body = ByteBuffer.allocate(128);
        PacketEncoder.writeString(body, name);
        PacketEncoder.writeString(body, password);
        send(c, register ? MessageType.REGISTER_REQUEST : MessageType.LOGIN_REQUEST, body);
        for (int i = 0; i < 500 && c.last == null; i++) {
            Thread.sleep(5);
            loop.tick();
        }
        check(c.last != null && !c.closed, "Missing login response");
        check(c.state == (success ? SessionState.AUTHENTICATED : SessionState.CONNECTED), "Authentication state");
        check(c.last.header().messageType() == (success ? MessageType.CHARACTER_LIST : MessageType.LOGIN_RESPONSE),
                "Login response type");
        return c;
    }

    private void enter(Client c, int id) {
        send(c, MessageType.ENTER_WORLD_REQUEST, ByteBuffer.allocate(4).putInt(id));
    }

    private void post(Client sender,String text) {
        send(sender,MessageType.CHAT_REQUEST,ByteBuffer.allocate(2048).put(text.getBytes(java.nio.charset.StandardCharsets.UTF_8)));
    }

    private void chat(Path file) throws Exception {
        var a=login("Sage","sample",true,true);
        var b=login("Merchant","sample",true,true);
        var c=login("Druid","sample",true,true);
        check(store.create(c.account,"River","wetlands"),"Create alternate");
        enter(a,store.list(a.account).getFirst().id());
        enter(b,store.list(b.account).getFirst().id());
        enter(c,store.list(c.account).getLast().id());
        post(a,"local Hello");
        check(a.messages.size()==1 && b.messages.size()==1 && c.messages.isEmpty(),"Map boundary");
        post(a,"wisper @druid Secret");
        check(a.messages.size()==2 && b.messages.size()==1 && c.messages.getFirst().contains("Secret"),"Whisper privacy");
        post(b,"leave trade");
        post(a,"trade Buy");
        post(a,"trade Again");
        check(a.messages.getLast().contains("Wait") && c.messages.size()==2 && b.messages.size()==2,"Trade limit and mute");
        post(b,"join trade");
        post(a,"world Greetings");
        post(a,"world Again");
        check(a.messages.getLast().contains("Wait") && c.messages.size()==3 && b.messages.size()==4,"World limit");
        post(a,"whisper @Nobody Hello");
        post(a,"local "+"x".repeat(241));
        check(b.messages.size()==4 && c.messages.size()==3,"Invalid messages");
        try (var db=java.sql.DriverManager.getConnection("jdbc:sqlite:"+file);
             var q=db.createStatement(); var rows=q.executeQuery("SELECT count(*),max(recipient) FROM chat_log")) {
            check(rows.next() && rows.getInt(1)==4 && "Druid".equals(rows.getString(2)),"Chat audit");
        }
        check(store.chatHistory("whisper","druid",0).size()==1 && store.chatHistory("","sage",3).size()==2,"Review filters");
        check(new PlayerStore(file).recordChat(a.account,1,"Sage","town","trade",null,"retry",System.currentTimeMillis())>0,"Persistent cooldown");
    }

    private void social(Client c,String action,int id) {
        String body=new com.google.gson.Gson().toJson(Map.of("action",action,"id",id));
        send(c,MessageType.SOCIAL_REQUEST,ByteBuffer.allocate(256).put(body.getBytes()));
    }

    private void trade() throws Exception {
        var a=login("Artisan","sample",true,true);
        var b=login("Collector","sample",true,true);
        int x=store.list(a.account).getFirst().id(), y=store.list(b.account).getFirst().id();
        var json=new com.google.gson.Gson();
        var initial=json.toJson(Map.of("rev",0,"serial",0,"gold",50,"slots",Map.of(),"vault",Map.of(),"drops",Map.of()));
        store.inventory(x,initial);
        store.inventory(y,initial);
        var item=Map.of("uid",1,"key","arming_sword","tier",1,"count",1,"definition",1,"instanceId","trade-test","craftedBy",a.username);
        check(store.saveInventory(x,0,json.toJson(Map.of("rev",1,"serial",1,"gold",50,"slots",Map.of("0",item),"vault",Map.of(),"drops",Map.of())),"craft"),"Seed craft");
        enter(a,x);
        enter(b,y);
        social(a,"trade",y);
        java.util.function.BiConsumer<Client,Map<String,Object>> request=(c,data)->
            send(c,MessageType.SOCIAL_REQUEST,ByteBuffer.allocate(512).put(json.toJson(data).getBytes()));
        request.accept(a,Map.of("action","offer","id",y,"version",a.social.get("version"),"slot","0","uid",1));
        var old=a.social.get("version");
        request.accept(a,Map.of("action","confirm","id",y,"version",old));
        request.accept(b,Map.of("action","offer","id",x,"version",old,"gold",13));
        var version=b.social.get("version");
        check(!version.equals(old),"Offer version");
        request.accept(a,Map.of("action","confirm","id",y,"version",old));
        request.accept(b,Map.of("action","confirm","id",x,"version",version));
        check(store.inventory(y,initial).equals(initial),"Stale acceptance");
        request.accept(a,Map.of("action","confirm","id",y,"version",version));
        var buyer=com.google.gson.JsonParser.parseString(store.inventory(y,initial)).getAsJsonObject();
        var seller=com.google.gson.JsonParser.parseString(store.inventory(x,initial)).getAsJsonObject();
        check(buyer.get("gold").getAsInt()==37 && seller.get("gold").getAsInt()==63,"Trade gold");
        var received=buyer.getAsJsonObject("slots").getAsJsonObject("0");
        check(seller.getAsJsonObject("slots").size()==0 && received.get("instanceId").getAsString().equals("trade-test")
                && received.get("craftedBy").getAsString().equals(a.username),"Trade identity");
        for(var c:List.of(a,b)) send(c,MessageType.SIGN_OUT,ByteBuffer.allocate(0));
    }

    private void parties() throws Exception {
        Client[] users=new Client[6];
        int[] ids=new int[6];
        for(int i=0;i<6;i++) {
            var c=users[i]=login("Team"+i,"sample",true,true);
            enter(c,ids[i]=store.list(c.account).getFirst().id());
            if(i==0) continue;
            social(users[0],"invite",ids[i]);
            social(c,"accept",ids[0]);
        }
        post(users[0],"party private-party");
        for(int i=0;i<6;i++)
            check(users[i].messages.stream().anyMatch(m->m.contains("private-party"))==(i<5),"Party isolation "+i);
        social(users[1],"leave",0);
        social(users[2],"invite",ids[5]);
        social(users[5],"accept",ids[2]);
        post(users[5],"party new-member");
        check(users[0].messages.getLast().contains("new-member") && users[1].messages.stream().noneMatch(m->m.contains("new-member")),"Replacement");
        post(users[1],"whisper Team3 confidential");
        check(users[3].messages.getLast().contains("confidential") && !users[0].messages.getLast().contains("confidential"),"Private character whisper");
        for(var c:users) send(c,MessageType.SIGN_OUT,ByteBuffer.allocate(0));
    }

    private void court(Client c,int op,int id) {
        send(c,MessageType.ARENA_REQUEST,ByteBuffer.allocate(5).put((byte)op).putInt(id));
    }
    private void arena(Path file) throws Exception {
        Client[] users=new Client[5];
        int[] ids=new int[5];
        var town=world.map("town");
        var point=town.point(town.nearest(town.services().get(118),2300,500));
        for(int i=0;i<5;i++) {
            var c=users[i]=login("Arena"+i,"sample",true,true);
            int id=ids[i]=store.list(c.account).getFirst().id();
            enter(c,id);
            if(i==1) {
                court(users[0],1,id);
                check(c.arena==null,"Remote challenge");
            }
        }
        for(int id:ids) {
            world.despawn(id);
            world.restore(id,"town",new MovementState.Location(point,point,0));
        }
        court(users[0],1,ids[1]);
        var old=users[1].arena;
        dispatcher.onTick(old.get("until").getAsLong());
        court(users[1],2,old.get("id").getAsInt());
        check(world.snapshot(ids[1]).region().equals("town"),"Stale acceptance");
        for(int i:new int[]{0,2}) {
            court(users[i],1,ids[i+1]);
            var prompt=users[i+1].arena;
            check(prompt.get("type").getAsString().equals("invite"),"Invite");
            court(users[i+1],2,prompt.get("id").getAsInt());
        }
        var a=users[0]; var b=users[1]; var spectator=users[4];
        long start=a.arena.get("start").getAsLong();
        check(start-loop.getTickCount()>290 && a.arena.get("end").getAsLong()==start+30000,"Timers");
        court(spectator,0,0);
        var matches=spectator.arena.getAsJsonArray("matches");
        check(matches.size()==2,"Concurrent list");
        court(spectator,4,matches.get(0).getAsJsonObject().get("id").getAsInt());
        var move=ByteBuffer.allocate(8).putInt(250).putInt(250);
        send(a,MessageType.MOVE_TO_REQUEST,move);
        check(!world.snapshot(ids[0]).moving(),"Countdown movement");
        while(loop.getTickCount()<=start+10) loop.tick();
        check(a.people.equals(Set.of(ids[0],ids[1])) && users[2].people.equals(Set.of(ids[2],ids[3])) &&
                spectator.people.equals(Set.of(ids[0],ids[1],ids[4])),"Instance isolation");
        send(spectator,MessageType.MOVE_TO_REQUEST,ByteBuffer.allocate(8).putInt(5250).putInt(5250));
        check(!world.snapshot(ids[4]).moving(),"Spectator motion");
        // Stage opponents in melee range, then use an ordinary, server-resolved basic attack.
        for(int i=0;i<3;i++) {
            world.despawn(ids[i]);
            var p=new NavigationMap.Point(250+i*500,250,0);
            world.restore(ids[i],"arena",new MovementState.Location(p,p,0));
        }
        send(a,MessageType.ATTACK_TARGET_REQUEST,ByteBuffer.allocate(4).putInt(-ids[2]));
        for(int i=0;i<120;i++) loop.tick();
        check(a.target==0,"Cross-match attack");
        send(a,MessageType.ATTACK_TARGET_REQUEST,ByteBuffer.allocate(4).putInt(-ids[1]));
        for(int i=0;i<15000 && !world.snapshot(ids[0]).region().equals("town");i++) loop.tick();
        check(a.arena.toString().contains("Arena0 wins"),"Death "+a.arena);
        for(int i:new int[]{0,1,4}) check(world.snapshot(ids[i]).position().equals(point),"Home location");
        check(world.snapshot(ids[2]).region().equals("arena"),"Other match interrupted");
        long deadline=users[2].arena.get("end").getAsLong();
        dispatcher.onTick(deadline);
        dispatcher.onTick(deadline+125);
        check(users[2].arena.toString().contains("Draw") && world.snapshot(ids[3]).position().equals(point),"Timeout");
        var ranks=store.arenaRanking();
        check(ranks.size()==4 && ranks.getFirst().rating()==1016 && ranks.getLast().rating()==984 &&
                ranks.get(1).draws()==1,"Elo");
        store.rateArena(ids[0],ids[1],0);
        var persisted=new PlayerStore(file).arenaRanking();
        check(persisted.getFirst().rating()==1015 && persisted.getLast().rating()==985 &&
                persisted.getFirst().wins()==1 && persisted.getLast().losses()==1 &&
                persisted.stream().allMatch(row->row.draws()==1),"Unequal Elo draw and persisted records");
        System.out.println("Arena isolation, spectator restrictions, expiry, death, draw, position and Elo passed");
    }

    private static void appearanceMigration(Path file) throws Exception {
        var old = new PlayerStore(file);
        long id = old.authenticate("Pine", "sample", true);
        // Recreate the pre-creator schema with an existing hero.
        try (var db = java.sql.DriverManager.getConnection("jdbc:sqlite:" + file.toAbsolutePath());
             var sql = db.createStatement()) {
            sql.execute("ALTER TABLE characters DROP COLUMN look");
        }
        var migrated = new PlayerStore(file);
        check(migrated.list(id).size()==1 && migrated.list(id).getFirst().look()==0, "Legacy look");
        long fresh = migrated.authenticate("Fern", "sample", true, true);
        check(migrated.roster(fresh).isEmpty(), "Unexpected automatic hero");
        for (int bad : new int[]{3,0x40,0x500,0x6000,0x50000,0x800000,0x5000000,0x50000000,-1})
            check(!migrated.create(fresh,"Invalid","town",bad), "Invalid appearance accepted");
        int look = 0x44745432;
        check(migrated.create(fresh,"Elm","town",look), "Custom hero");
        var again = new PlayerStore(file);
        check(again.roster(fresh).getFirst().look()==look && again.list(fresh).getFirst().look()==look,
                "Appearance lost on restart");
        Files.delete(file);
    }

    public static void main(String[] args) throws Exception {
        var file = Files.createTempDirectory(Path.of("build"), "accounts-").resolve("test.sqlite");
        appearanceMigration(file.resolveSibling("migration.sqlite"));
        var maps = Map.of("town", NavigationMap.load(Path.of("maps/town.nav")),
                "wetlands", NavigationMap.load(Path.of("maps/wetlands.nav")));
        int id;
        MovementState.Location saved;
        var first = new AccountTest(file, maps);
        try {
            var guest = new Client();
            first.enter(guest, 1);
            check(guest.closed && first.world.snapshot(1) == null, "Guest entered");
            var user = first.login("Ranger", "test-password", true, true);
            first.login("ranger", "other", true, false);
            first.login("Ranger", "wrong", false, false);
            check(first.store.list(user.account).getFirst().name().equals("Ranger"), "Starter");
            int ranger = first.store.list(user.account).getFirst().id();
            check(first.store.roster(user.account).getFirst().inventory() == null, "Preview wrote inventory");
            first.store.inventory(ranger, """
                    {"slots":{"main_hand":{"key":"scythe","tier":6},"helmet":{"key":"mail_coif","tier":3},
                    "0":{"key":"katana","tier":2}},"vault":{"0":{"key":"mace","tier":4}}}
                    """);
            var body = ByteBuffer.allocate(64);
            PacketEncoder.writeString(body, "Willow");
            first.send(user, MessageType.CREATE_CHARACTER, body.put((byte)2));
            id = first.store.list(user.account).get(1).id();
            var roster = ByteBuffer.wrap(user.last.payload());
            PacketDecoder.readString(roster);
            check(roster.get()==2 && roster.getInt()==ranger, "Roster order");
            check(PacketDecoder.readString(roster).equals("Ranger"), "Saved character");
            roster.get();
            check(roster.get()==2, "Only worn items");
            check(PacketDecoder.readString(roster).equals("helmet") && PacketDecoder.readString(roster).equals("mail_coif")
                    && roster.get()==3, "Saved armor");
            check(PacketDecoder.readString(roster).equals("main_hand") && PacketDecoder.readString(roster).equals("scythe")
                    && roster.get()==6, "Saved weapon");
            check(roster.getInt()==id && PacketDecoder.readString(roster).equals("Willow") && roster.get()==2,
                    "New character");
            check(roster.get()==1 && PacketDecoder.readString(roster).equals("main_hand")
                    && PacketDecoder.readString(roster).equals("arming_sword") && roster.get()==1 && !roster.hasRemaining(),
                    "Starter equipment");
            var stranger = first.login("Stranger", "other", true, true);
            first.enter(stranger, id);
            check(stranger.state == SessionState.AUTHENTICATED && first.world.snapshot(id) == null, "Foreign character");
            first.enter(user, id);
            check("Willow".equals(user.name), "Wrong character");
            var duplicate = first.login("Ranger", "test-password", false, true);
            first.enter(duplicate, id);
            check(duplicate.state == SessionState.AUTHENTICATED, "Duplicate entry");
            first.send(user, MessageType.MOVE_TO_REQUEST, ByteBuffer.allocate(8).putInt(-11250).putInt(-4750));
            for (int i = 0; i < 7; i++) first.loop.tick();
            saved = first.world.location(id);
            check(saved.progress() > 0, "Expected partial movement");
            first.send(user, MessageType.STOP_REQUEST, ByteBuffer.allocate(0));
            for (int i = 0; i < 201; i++) first.loop.tick();
            check(first.store.list(user.account).get(1).location().equals(saved), "Periodic save");
            first.send(user, MessageType.MOVE_TO_REQUEST, ByteBuffer.allocate(8).putInt(-11250).putInt(-4750));
            first.loop.tick();
            saved = first.world.location(id);
            first.dispatcher.onDisconnect(user);
            first.loop.tick();
            check(first.world.snapshot(id) == null, "Despawn");
            check(first.store.list(user.account).get(1).location().equals(saved), "Disconnect save");
        } finally { first.dispatcher.shutdown(); }
        var restart = new AccountTest(file, maps);
        try {
            var user = restart.login("Ranger", "test-password", false, true);
            restart.enter(user, id);
            check(restart.world.location(id).equals(saved), "Restore after reopening database");
            check(!restart.world.snapshot(id).moving(), "Old path resumed");
            restart.send(user, MessageType.MOVE_TO_REQUEST, ByteBuffer.allocate(8).putInt(-250).putInt(250));
            restart.loop.tick();
            check(!restart.world.location(id).equals(saved), "Cannot redirect after restore");
            restart.chat(file);
            restart.parties();
            restart.trade();
            restart.arena(file);
        } finally { restart.dispatcher.shutdown(); }
        check(new PlayerStore(file).list(1).get(1).location().equals(restart.world.location(id)), "Shutdown save");
        Files.delete(file);
        Files.delete(file.getParent());
        System.out.println("Login, ownership, selection, disconnect and restart checks passed");
    }
}
