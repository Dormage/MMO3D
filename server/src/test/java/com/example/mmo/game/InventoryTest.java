package com.example.mmo.game;

import com.example.mmo.application.InventoryService;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.protocol.*;
import com.google.gson.*;
import java.nio.file.*;
import java.util.*;

public final class InventoryTest {
    private final NavigationMap map;
    private final World world;
    private final PlayerStore store;
    private final int id;
    private InventoryService bag;
    private final Path file;

    private InventoryTest() throws Exception {
        file = Files.createTempDirectory(Path.of("build"), "items-").resolve("db.sqlite");
        store = new PlayerStore(file);
        long account = store.authenticate("Keeper","sample",true);
        id = store.list(account).getFirst().id();
        map = NavigationMap.load(Path.of("maps/town.nav"));
        world = new World(Map.of("town",map));
        world.spawn(id,"town");
        bag = new InventoryService(id,world,store);
    }

    private static void check(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    private JsonObject state() {
        return JsonParser.parseString(bag.snapshot("")).getAsJsonObject().getAsJsonObject("state");
    }

    private JsonObject item(String slot) {
        return state().getAsJsonObject("slots").getAsJsonObject(slot);
    }

    private void at(int service) {
        var p = map.point(map.nearest(map.services().get(service),2300,400));
        world.despawn(id);
        world.restore(id,"town",new MovementState.Location(p,p,0));
        check(world.nearService(id,service),"Station unreachable");
    }

    private void send(boolean ok,String action,String src,Object... fields) {
        var command = new HashMap<String,Object>();
        command.put("action",action);
        command.put("rev",state().get("rev").getAsLong());
        if (src != null) {
            command.put("src",src);
            command.put("uid",item(src).get("uid"));
        }
        for (int i=0; i<fields.length; i+=2) command.put((String)fields[i],fields[i+1]);
        var old = state();
        String error = bag.request(new Gson().toJson(command));
        check(ok == error.isEmpty(),command+" result "+error);
        if (!ok) check(state().equals(old),"Rejected command mutated state");
        else check(state().get("rev").getAsLong() == old.get("rev").getAsLong()+1,"Wrong revision");
    }

    private void reopen() throws Exception {
        var saved = state();
        bag = new InventoryService(id,world,new PlayerStore(file));
        check(saved.equals(state()),"Inventory changed on reload");
    }

    private void fixture(int seq) throws Exception {
        var packet = Packet.create(seq,MessageType.INVENTORY_UPDATE,
                bag.snapshot("").getBytes(java.nio.charset.StandardCharsets.UTF_8));
        Files.write(Path.of("build/items-"+seq+".bin"), new PacketEncoder().encode(packet));
    }

    private void run() throws Exception {
        fixture(1);
        var stale = new InventoryService(id,world,store);
        send(false,"move","0","dest","28");
        send(false,"equip","0","uid",999);
        send(false,"equip","18");
        send(true,"equip","0");
        check(!stale.request("{\"action\":\"equip\",\"src\":\"0\",\"uid\":2,\"rev\":0}").isEmpty(),"Stale save");
        send(false,"equip","1","rev",0);
        send(true,"equip","1");
        check(item("main_hand").get("key").getAsString().equals("great_bow") &&
                !bag.equipment().containsKey("off_hand"),"Two handed swap");
        send(false,"equip","0");
        send(false,"unequip","main_hand");
        send(true,"equip","13");
        send(true,"equip","14");
        check(bag.equipment().containsKey("ring2"),"Ring placement");
        send(true,"unequip","ring2","dest","14");
        for (String slot : List.of("7","8","9","10","11","12","15")) send(true,"equip",slot);
        send(false,"split","18","amount",9);
        send(true,"split","18","amount",3);
        send(true,"move","7","dest","18");
        check(item("18").get("count").getAsInt()==9,"Merge");
        send(true,"move","2","dest","3");
        send(true,"drop","3");
        long drop = bag.nearby().getFirst();
        fixture(2);
        reopen();
        send(false,"bank_gold",null,"bank","BANK_CITY_1","deposit",true,"amount",1);
        at(107);
        send(false,"pickup",null,"drop_id",drop);
        send(false,"buy",null,"station",107,"shop","starter_blacksmith","offer","sword","price",0);
        world.despawn(id);
        world.spawn(id,"town");
        send(true,"pickup",null,"drop_id",drop);
        send(false,"pickup",null,"drop_id",drop);
        send(true,"drop","2");
        send(true,"pickup_nearby",null);
        at(105);
        check(bag.quests().complete("joining_the_world",105)==null,"Guide welcome");
        at(106);
        check(bag.quests().accept("wolf_pelts_for_hunter",106)==null,"Quest accept");
        check(bag.quests().complete("wolf_pelts_for_hunter",106)==null,"Quest complete");
        check(bag.quests().complete("wolf_pelts_for_hunter",106)!=null,"Repeated quest turn-in");
        at(103);
        send(true,"bank_item","18","bank","BANK_CITY_1","from",0,"to",1,"dest","44");
        send(true,"bank_gold",null,"bank","BANK_CITY_1","deposit",true,"amount",20);
        reopen();
        send(true,"bank_gold",null,"bank","BANK_CITY_1","deposit",false,"amount",15);
        send(true,"bank_item",null,"bank","BANK_CITY_1","from",1,"to",0,"src","44","dest","18",
                "uid",state().getAsJsonObject("vault").getAsJsonObject("44").get("uid"));
        at(101);
        send(true,"buy",null,"station",101,"offer","guard");
        send(true,"sell","19","station",101);
        at(102);
        send(false,"craft",null,"station",102,"offer","gloves");
        for(String key:List.of("seasoned_wood","smelted_metal","knowledge_fragment"))
            check(bag.adminGiveItem(key,2,6).isEmpty(),"Crafting fixture");
        send(true,"craft",null,"station",102,"offer","gloves_t2");
        send(true,"refine",null,"station",102,"offer","spine");
        send(false,"refine",null,"station",102,"offer","spine");
        at(104);
        send(true,"auction_create","19","key","razor_fang","tier",1,"count",1,"price",75,"sell",true);
        reopen();
        send(true,"auction_cancel",null,"id",1);
        send(false,"auction_fill",null,"id",1,"count",1);
        send(true,"auction_create",null,"key","straight_guard","tier",1,"count",2,"price",4,"sell",false);
        reopen();
        // A second character gets its own starter set. Fill every bag cell
        // before attempting a two-handed swap that also needs room for a shield.
        int other = store.list(store.authenticate("Visitor","sample",true)).getFirst().id();
        world.spawn(other,"town");
        bag = new InventoryService(other, world, store);
        check(state().get("rev").getAsLong() == 0, "Inventory crossed characters");
        send(true,"equip","0");
        for (int i=0; i<8; i++) send(true,"split","18","amount",1);
        send(true,"split","19","amount",1);
        send(false,"equip","1");
        send(false,"split","19","amount",1);
        check(bag.equipment().containsKey("off_hand"), "Full bag lost shield");
        System.out.println("Inventory, equipment, drops, stations, escrow and persistence passed");
    }

    private void npcEditor() throws Exception {
        var dir=file.getParent();
        check(bag.adminAdjustGold(5).isEmpty(),"Seed test gold");
        world.enableNpcs("town",dir);
        var layer=world.npcs("town");
        var old=new NpcLayout.Draft((String)layer.editor().get("revision"),List.of());
        at(103);
        var point=map.reachableGround().stream().filter(p->p.horizontal().distanceSquared(map.services().get(103).horizontal())>100000000).findFirst().orElseThrow();
        var banker=new NpcLayout.Row(103,"service_103",point.x()/1000.,point.y()/1000.,point.height()/1000.,90);
        try {
            layer.save(new NpcLayout.Draft(old.revision(),List.of(banker,banker)));
            throw new AssertionError("Duplicate banker accepted");
        } catch(IllegalArgumentException expected) { check(world.nearService(id,103),"Invalid draft changed services"); }
        layer.save(new NpcLayout.Draft(old.revision(),List.of(banker)));
        send(false,"bank_gold",null,"bank","BANK_CITY_1","deposit",true,"amount",1);
        world.despawn(id);
        world.restore(id,"town",new MovementState.Location(point,point,0));
        send(true,"bank_gold",null,"bank","BANK_CITY_1","deposit",true,"amount",1);
        world.enableNpcs("town",dir);
        var loaded=world.npcs("town");
        check(loaded.packet().equals(layer.packet()) && world.nearService(id,103),"Edited banker did not persist");
        try {
            loaded.save(old);
            throw new AssertionError("Stale layout accepted");
        } catch(IllegalArgumentException expected) { check(world.nearService(id,103),"Stale edit changed layout"); }
        loaded.save(new NpcLayout.Draft((String)loaded.editor().get("revision"),List.of()));
        send(false,"bank_gold",null,"bank","BANK_CITY_1","deposit",false,"amount",1);
        var marsh=NavigationMap.load(Path.of("maps/wetlands.nav"));
        var remote=new World(Map.of("wetlands",marsh));
        remote.enableNpcs("wetlands",dir);
        var p=marsh.reachableGround().getFirst();
        var hunter=new NpcLayout.Row(106,"service_106",p.x()/1000.,p.y()/1000.,p.height()/1000.,-45);
        var npcs=remote.npcs("wetlands");
        npcs.save(new NpcLayout.Draft((String)npcs.editor().get("revision"),List.of(hunter)));
        remote.restore(id,"wetlands",new MovementState.Location(p,p,0));
        bag=new InventoryService(id,remote,store);
        check(remote.nearNpc(id,106),"Wetlands Hunter interaction range");
        System.out.println("NPC movement, deletion, persistence, banker range and Wetlands Hunter passed");
    }

    public static void main(String[] args) throws Exception {
        var test = new InventoryTest();
        try { test.run(); }
        finally { Files.delete(test.file); Files.delete(test.file.getParent()); }
        var editor=new InventoryTest();
        try { editor.npcEditor(); }
        finally {
            Files.deleteIfExists(editor.file.resolveSibling("town-npcs.json"));
            Files.deleteIfExists(editor.file.resolveSibling("wetlands-npcs.json"));
            Files.delete(editor.file);
            Files.delete(editor.file.getParent());
        }
    }
}
