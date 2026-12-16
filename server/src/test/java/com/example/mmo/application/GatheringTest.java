package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.game.navigation.MovementPathfinder;
import com.example.mmo.persistence.PlayerStore;
import com.google.gson.JsonParser;
import java.nio.file.*;
import java.util.*;
import static com.example.mmo.application.BattleTest.check;

public final class GatheringTest {
    static InventoryService.Bag state(InventoryService bag) {
        var json=JsonParser.parseString(bag.snapshot("")).getAsJsonObject().get("state");
        return InventoryService.JSON.fromJson(json,InventoryService.Bag.class);
    }
    public static void main(String[] args) throws Exception {
        var dir=Files.createTempDirectory(Path.of("build"),"harvest-");
        try {
            var store=new PlayerStore(dir.resolve("test.sqlite"));
            int id=store.list(store.authenticate("Miner","sample",true)).getFirst().id();
            var maps=new HashMap<String,NavigationMap>();
            for(String region:Gathering.CONFIG.getAsJsonObject("regions").keySet())
                maps.put(region,NavigationMap.load(Path.of("maps/"+region+".nav")));
            var world=new World(maps);
            for(String region:maps.keySet()) {
                var field=new Gathering(world,region,new Random(42));
                check(field.nodes.stream().map(Gathering.Node::point).distinct().count()==20,"sites "+region);
                if(region.equals("sobioor")) {
                    var map=maps.get(region);
                    var paths=new MovementPathfinder(map);
                    int start=map.nearest(map.spawn(),750,500);
                    for(var kind:List.of("wood","ore")) {
                        var pool=field.nodes.stream().filter(n->n.kind.equals(kind)).toList();
                        check(pool.size()==10 && pool.getFirst().sites.size()==20,kind);
                        for(var site:pool.getFirst().sites)
                            check(!paths.findPath(start,map.surface(site,0),map.size()*4).isEmpty(),"Unreachable "+kind+" "+site);
                    }
                }
            }
            var b=new Battle(world,"island",null);
            for(String key:Battle.MODELS.keySet()) {
                var mob=new Battle.Mob(new MonsterPopulation.View(1,key,maps.get("island").spawn(),0));
                check(mob.hp>0 && mob.reach>0,key);
            }
            try {
                InventoryService.definition("bilewraith_heart",2);
                throw new AssertionError("Private item can enter a player bag");
            } catch(IllegalArgumentException expected) {}
            var field=b.gathering;
            var node=field.nodes.stream().filter(n->n.kind.equals("ore")).findFirst().orElseThrow();
            int handle=node.id, site=node.site;
            world.restore(id,"island",new MovementState.Location(node.point(),node.point(),0));
            var bag=new InventoryService(id,world,store);
            var h=new Battle.Hero(id,bag);
            b.heroes.put(id,h);
            field.request(b,h,handle);
            check(h.work==null && node.hp==10,"wrong tool");
            var snapshot=state(bag);
            var slot=snapshot.slots.entrySet().stream().filter(e->e.getValue().key().equals("pickaxe")).findFirst().orElseThrow();
            bag.request(InventoryService.JSON.toJson(Map.of("action","equip","src",slot.getKey(),
                "uid",slot.getValue().uid(),"rev",snapshot.rev)));
            field.request(b,h,handle);
            b.step(1);
            check(node.worker==id && node.contact==73,"T1 swing");
            b.cancel(h);
            b.step(74);
            check(node.worker==0 && node.hp==10,"cancel before contact");
            field.request(b,h,handle);
            for(int i=0;i<10;i++) {
                b.step(121+i*120);
                b.step(192+i*120);
                check(node.hp==10-i,"early damage");
                b.step(193+i*120);
                check(node.hp==9-i,"hit");
            }
            var drops=state(new InventoryService(id,world,store)).drops;
            check(drops.size()==1 && drops.values().iterator().next().item().key().equals("ore"),"persistent ore");
            b.step(node.due-1);
            check(node.hp==0,"early respawn");
            b.step(node.due);
            check(node.hp==10 && node.id!=handle && node.site!=site,"fresh site");
            field.request(b,h,handle);
            check(h.work==null,"stale node");
            System.out.println("Monster kits, tool checks, cancel, ten contacts, saved loot and respawn passed");
        } finally {
            try(var paths=Files.list(dir)) {
                for(var path:paths.toList()) Files.delete(path);
            }
            Files.delete(dir);
        }
    }
}
