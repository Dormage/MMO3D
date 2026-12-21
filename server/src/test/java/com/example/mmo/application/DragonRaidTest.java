package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import java.nio.file.*;
import java.util.*;
import static com.example.mmo.application.BattleTest.check;

/** Real lair geometry, private SQLite and an isolated simulation clock. */
public class DragonRaidTest {
    static final String REGION="dragon_lair";
    static void crowd(World world, NavigationMap map) {
        var pack=MonsterPopulation.load(world).get(REGION);
        pack.summonBrood(0);
        var bodies=new HashMap<Integer,Battle.Mob>();
        for(var view:pack.snapshot()) {
            var mob=new Battle.Mob(view);
            bodies.put(view.id(),mob);
            pack.body(view.id(),mob.reach,mob.radius);
        }
        check(bodies.size()==4,"Expected adult and three whelps");
        double closest=Double.MAX_VALUE;
        var reached=new HashSet<Integer>();
        for(int tick=1;tick<=5200;tick++) {
            int side=tick<=2600 ? 1 : -1;
            var goal=map.point(map.nearest(new NavigationMap.Point(11000*side,22000,0),2000,2000));
            var prey=new World.Snapshot(1,REGION,goal,MovementOwner.NONE,0,tick,false);
            pack.advance(tick,List.of(prey));
            var team=pack.snapshot();
            for(var a:team) {
                var body=bodies.get(a.id());
                if(side<0 && Battle.distance(a.position(),goal)<=body.reach+body.radius) reached.add(a.id());
                for(var b:team) if(b.id()>a.id()) {
                    double gap=Battle.distance(a.position(),b.position())-body.radius-bodies.get(b.id()).radius;
                    closest=Math.min(closest,gap);
                }
            }
        }
        System.out.println("Raid minimum body clearance "+closest+" m, reached "+reached.size());
        check(closest>=0,"Overlapping dragons");
        check(reached.size()==4,"Blocked pursuit "+pack.snapshot());
    }

    public static void main(String[] args) throws Exception {
        Path dir=Files.createTempDirectory(Path.of("build"),"lair-");
        try {
            var file=dir.resolve("raid.sqlite");
            var store=new PlayerStore(file);
            var map=NavigationMap.load(Path.of("maps",REGION+".nav"));
            var world=new World(Map.of(REGION,map));
            crowd(world,map);
            var pop=MonsterPopulation.load(world).get(REGION);
            var battle=new Battle(world,REGION,pop);
            battle.raid.attach(store);
            battle.step(0);
            var boss=battle.mobs.values().iterator().next();
            check(pop.snapshot().size()==1 && boss.species.equals("black_dragon"),"Adult alone");
            var players=new ArrayList<Battle.Hero>();
            for(int i=0;i<10;i++) {
                int id=store.list(store.authenticate("Raider"+i,"arena_test",true)).getFirst().id();
                store.travel(id,"town",REGION,map.spawn());
                world.spawn(id,REGION);
                OssivarTest.equip(store,id,"longsword");
                var h=new Battle.Hero(id,new InventoryService(id,world,store));
                battle.heroes.put(id,h);
                players.add(h);
            }
            var first=players.getFirst();
            for(int i=1;i<=100;i++) pop.advance(i,List.of(world.snapshot(first.id)));
            check(!pop.awakened() && pop.snapshot().getFirst().target()==0,"Portal arrival triggered aggro");
            var door=map.point(map.nearest(new NavigationMap.Point(0,34000,0),750,500));
            world.despawn(first.id);
            world.restore(first.id,REGION,new MovementState.Location(door,door,0));
            pop.advance(101,List.of(world.snapshot(first.id)));
            battle.step(105);
            var call=battle.raid.casts.get(boss.id);
            check(pop.awakened() && call!=null && call.key().equals("call_brood"),"Door pull");
            world.revive(first.id);
            for(int i=106;i<=450;i++) {
                pop.advance(i,List.of(world.snapshot(first.id)));
                if(i%5==0) battle.step(i);
            }
            check(pop.snapshot().size()==4 && battle.mobs.size()==4,"Three summons");
            check(boss.target==first.id && boss.point.y()>-3000,"Follow into vestibule");
            long ready=new PlayerStore(file).broodReady();
            check(ready>System.currentTimeMillis()+1790000 && !store.claimBrood(ready-1,ready+1),"Durable cooldown");
            battle.hit(first,boss,1500);
            pop.advance(451,List.of());
            battle.step(455);
            check(boss.hp==boss.original && !pop.awakened(),"Wipe must reset health");
            for(var mob:battle.mobs.values()) if(mob!=boss) pop.died(mob.id,456);
            var home=boss.point;
            for(var h:players) {
                world.despawn(h.id);
                world.restore(h.id,REGION,new MovementState.Location(home,home,0));
            }
            pop.advance(460,players.stream().map(h->world.snapshot(h.id)).toList());
            battle.step(460);
            check(battle.raid.casts.get(boss.id).key().equals("nullfire") && pop.snapshot().size()==1,"Re-pull summoned early");
            battle.step(590);
            battle.step(730);
            var slam=battle.raid.casts.get(boss.id);
            check(slam.key().equals("wingstorm"),"No flight");
            var escaped=players.getLast();
            world.revive(escaped.id);
            int safe=escaped.hp;
            int before=first.hp;
            battle.step(slam.end());
            check(first.hp<before && first.controlled() && players.get(1).controlled(),"Area stun");
            check(escaped.hp>=safe && !escaped.controlled(),"Dodge");
            before=first.hp;
            battle.step(slam.end()+5);
            check(first.hp==before,"Double hit");
            battle.step(slam.end()+155);
            for(var h:players.subList(0,9)) battle.hit(h,boss,100000);
            check(boss.hp==boss.original/10,"Ward bypass");
            world.despawn(escaped.id);
            world.restore(escaped.id,REGION,new MovementState.Location(home,home,0));
            var curse=new Battle.Cast(0,"curse_t6",boss.id,battle.now,battle.now);
            battle.strike(escaped,boss,curse,Battle.BOOK.getAsJsonObject(curse.key()));
            check(boss.hp==boss.original/10 && boss.count("curse_dot")>0,"Curse applies stacks only");
            battle.hit(first,boss,100000);
            check(boss.hp==0 && pop.snapshot().isEmpty(),"Tenth contributor");
            check(store.broodReady()==ready,"Death reset cooldown");
            check(store.claimBrood(ready,ready+DragonRaid.COOLDOWN_MS),"Expiry");
            System.out.println("Dragon lair pull, pursuit, brood, persistent cooldown, wipe, AoE, dodge and ten-player ward passed");
        } finally {
            try(var files=Files.list(dir)) {
                for(var file:files.toList()) Files.delete(file);
            }
            Files.delete(dir);
        }
    }
}
