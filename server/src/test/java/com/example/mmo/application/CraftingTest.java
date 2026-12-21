package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import com.google.gson.*;
import java.nio.file.*;
import java.util.*;

public final class CraftingTest {
    private static void check(boolean ok,String message) {
        if(!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        var map=NavigationMap.load(Path.of("maps/town.nav"));
        var world=new World(Map.of("town",map));
        var point=map.point(map.nearest(map.services().get(102),2300,500));
        var store=new PlayerStore(Files.createTempDirectory(Path.of("build"),"craft-").resolve("db.sqlite"));
        int id=store.list(store.authenticate("Artisan","sample",true)).getFirst().id();
        world.restore(id,"town",new MovementState.Location(point,point,0));
        var recipes=InventoryService.read("../data/crafting.json");
        var goods=InventoryService.read("inventory.json");
        var catalog=new HashSet<>(InventoryService.GEAR.keySet());
        catalog.addAll(List.of("cape","gloves"));
        check(recipes.size()==catalog.size()*6 && InventoryService.marketTypes().size()==recipes.size(),"Coverage");
        var uuids=new HashSet<String>();
        int max=0;
        var bag=new InventoryService(id,world,store);
        for(String key:catalog) {
            int previous=0;
            for(int tier=1;tier<=6;tier++) {
                String pattern=key+"_t"+tier;
                var cost=recipes.getAsJsonObject(pattern).getAsJsonObject("cost");
                var inputs=new InventoryService.Bag();
                inputs.slots.put("main_hand",inputs.mint("arming_sword",1,1));
                int total=0,slot=0;
                for(String station:List.of("SAWMILL","FURNACE","ESSENCE")) {
                    String part=goods.getAsJsonObject(station).getAsJsonArray("outputs").get(tier-1).getAsString();
                    int n=cost.get(part).getAsInt();
                    check(n>0,pattern);
                    total+=n;
                    for(;n>0;n-=99) inputs.slots.put(""+slot++,inputs.mint(part,tier,Math.min(n,99)));
                }
                check(total>previous*2,pattern+" progression");
                previous=total;
                boolean catalyst=tier==6 && InventoryService.GEAR.has(key)
                        && InventoryService.GEAR.getAsJsonObject(key).get("slot").getAsString().equals("main_hand")
                        && !Set.of("pickaxe","woodcutting_axe").contains(key);
                check(cost.size()==(catalyst?4:3),pattern);
                if(catalyst || tier==2) {
                    var wrong=InventoryService.JSON.fromJson(InventoryService.JSON.toJson(inputs),InventoryService.Bag.class);
                    if(!catalyst) wrong.slots.put("0",wrong.mint("seasoned_wood",1,wrong.slots.get("0").count()));
                    bag=seed(store,world,id,bag,wrong);
                    var before=bag.snapshot("");
                    check(!craft(bag,pattern).isEmpty() && before.equals(bag.snapshot("")),"Invalid inputs accepted "+pattern);
                }
                if(catalyst) {
                    var grades=Map.of("prism_shard",4,"azure_scale",5,"solar_thread",6);
                    var part=grades.keySet().stream().filter(cost::has).findFirst().orElseThrow();
                    inputs.slots.put(""+slot++,inputs.mint(part,grades.get(part),1));
                }
                max=Math.max(max,slot);
                check(slot<=InventoryService.BAG,"Too many stacks "+pattern);
                bag=seed(store,world,id,bag,inputs);
                String error=craft(bag,pattern);
                check(error.isEmpty(),pattern+" "+error);
                var result=JsonParser.parseString(bag.snapshot("")).getAsJsonObject().getAsJsonObject("state").getAsJsonObject("slots");
                var item=result.getAsJsonObject("0");
                check(result.size()==2 && item.get("key").getAsString().equals(key) && item.get("tier").getAsInt()==tier
                        && item.get("craftedBy").getAsString().equals("Artisan")
                        && uuids.add(item.get("instanceId").getAsString()),pattern+" output");
            }
        }
        System.out.println("Passed "+uuids.size()+" recipes, grades, catalysts, UUIDs and rollback. Max slots "+max);
    }

    static String craft(InventoryService bag,String pattern) {
        return bag.request(InventoryService.JSON.toJson(Map.of("action","craft","station",102,
                "offer",pattern,"rev",bag.revision(),"cost",Map.of(),"tier",1)));
    }

    static InventoryService seed(PlayerStore store,World world,int id,InventoryService bag,InventoryService.Bag input) throws Exception {
        input.rev=bag.revision()+1;
        check(store.saveInventory(id,bag.revision(),InventoryService.JSON.toJson(input)),"Fixture conflict");
        return new InventoryService(id,world,store);
    }
}
