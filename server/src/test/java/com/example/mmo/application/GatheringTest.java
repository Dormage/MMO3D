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
                if(region.equals("sobioor") || region.equals("town")) {
                    var map=maps.get(region);
                    var paths=new MovementPathfinder(map);
                    int start=map.nearest(map.spawn(),750,500);
                    for(var kind:List.of("wood","ore")) {
                        var pool=field.nodes.stream().filter(n->n.kind.equals(kind)).toList();
                        check(pool.size()==10 && pool.getFirst().sites.size()==(region.equals("town")?15:20),kind);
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
            var terrain=MonsterPopulation.load(world).get("island");
            field.enableEditor(dir,terrain);
            var locations=new HashMap<String,double[][]>();
            for(var kind:Gathering.KINDS) {
                var pool=field.nodes.stream().filter(n->n.kind.equals(kind)).findFirst().orElseThrow().sites;
                locations.put(kind,pool.stream().map(p->new double[]{p.x()/1000.,p.y()/1000.}).toArray(double[][]::new));
            }
            var rev=(String)field.editorLayout().get("revision");
            var tuned=Map.of("ore",new Gathering.Settings(7,8),"wood",new Gathering.Settings(5,13));
            var wood=locations.get("wood");
            locations.put("wood",Arrays.copyOf(wood,4));
            try {
                field.saveLayout(new Gathering.Layout(rev,locations,tuned));
                throw new AssertionError("Too few points accepted");
            } catch(IllegalArgumentException expected) { check(expected.getMessage().contains("spawn point"),"Capacity validation"); }
            locations.put("wood",Arrays.copyOf(wood,5));
            field.saveLayout(new Gathering.Layout(rev,locations,tuned));
            field.respawn(0);
            var tree=field.nodes.stream().filter(n->n.kind.equals("wood")).findFirst().orElseThrow();
            int previousSite=tree.site;
            tree.hp=0; tree.due=100;
            field.respawn(99);
            check(tree.hp==0,"Early tree respawn");
            field.respawn(100);
            check(tree.hp==10 && tree.site==previousSite,"Only free tree point");
            rev=(String)field.editorLayout().get("revision");
            locations.put("wood",Arrays.copyOf(wood,12));
            var draft=new Gathering.Layout(rev,locations,tuned);
            field.saveLayout(draft);
            field.respawn(0);
            check(field.nodes.size()==12,"Live resource counts");
            var reload=new Gathering(world,"island",new Random(8));
            reload.enableEditor(dir,terrain);
            check(reload.nodes.size()==12 && reload.editorLayout().get("settings").equals(tuned),"Resource reload");
            check(reload.nodes.stream().filter(n->n.kind.equals("wood")).allMatch(n->n.sites.size()==12 &&
                    n.cooldown==13*GameLoop.TICKS_PER_SECOND),"Wood settings");
            try {
                field.saveLayout(draft);
                throw new AssertionError("Stale resource edit accepted");
            } catch(IllegalArgumentException expected) { check(expected.getMessage().contains("Reload"),"Revision validation"); }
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
            var start=maps.get("island").reachableGround().stream()
                .filter(p->Battle.distance(p,node.point())>4 && Battle.distance(p,node.point())<8)
                .findFirst().orElseThrow();
            world.despawn(id);
            world.restore(id,"island",new MovementState.Location(start,start,0));
            check(world.move(id,maps.get("island").spawn().horizontal(),0)==World.Result.ACCEPTED,"manual walk");
            check(!world.chase(id,node.point(),0),"automatic pursuit must respect manual walking");
            field.request(b,h,handle);
            check(h.work==node && world.snapshot(id).owner()==MovementOwner.COMBAT_CHASE,"manual gather redirects");
            b.cancel(h);
            check(!world.snapshot(id).moving(),"cancel resource approach");
            world.despawn(id);
            world.restore(id,"island",new MovementState.Location(node.point(),node.point(),0));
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
            check(node.due==193+9*120+8*GameLoop.TICKS_PER_SECOND,"Custom ore cooldown");
            b.step(node.due-1);
            check(node.hp==0,"early respawn");
            b.step(node.due);
            check(node.hp==10 && node.id!=handle && node.site!=site,"fresh site");
            field.request(b,h,handle);
            check(h.work==null,"stale node");
            var box=new double[][]{{-400,-400},{400,-400},{400,400},{-400,400}};
            var zones=List.of(new SpawnArea(1,"wood",box,new int[]{0,1,2},1),
                              new SpawnArea(2,"wood",box,new int[]{3,4,5},2));
            var revision=(String)field.editorLayout().get("revision");
            try {
                field.saveLayout(new Gathering.Layout(revision,locations,tuned,List.of(zones.getFirst(),
                        new SpawnArea(2,"wood",box,new int[]{2,3},1))));
                throw new AssertionError("Double assignment accepted");
            } catch(IllegalArgumentException expected) {check(expected.getMessage().contains("one polygon"),"Duplicate validation");}
            field.saveLayout(new Gathering.Layout(revision,locations,tuned,zones));
            field.respawn(0);
            var restored=new Gathering(world,"island",new Random(7));
            restored.enableEditor(dir,terrain);
            for(var f:List.of(field,restored)) {
                for(var zone:zones) {
                    var trees=f.nodes.stream().filter(n->n.areaId==zone.id()).toList();
                    check(trees.size()==zone.count(),"Resource polygon limit");
                    for(var t:trees) { t.hp=0; t.due=100; }
                    f.respawn(100);
                    for(var t:trees) check(t.hp==10 && Arrays.stream(zone.indices()).anyMatch(i->
                            t.point().x()==Math.round(wood[i][0]*1000) && t.point().y()==Math.round(wood[i][1]*1000)),
                            "Tree respawn escaped its polygon");
                }
            }
            System.out.println("Monster kits, tool checks, cancel, ten contacts, saved loot and respawn passed");
        } finally {
            try(var paths=Files.list(dir)) {
                for(var path:paths.toList()) Files.delete(path);
            }
            Files.delete(dir);
        }
    }
}
