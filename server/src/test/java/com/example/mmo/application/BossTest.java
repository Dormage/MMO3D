package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import java.nio.file.*;
import java.util.*;

/** Two independently equipped characters on the actual island grid, no direct hit injection. */
public final class BossTest {
    static final List<String> BOSSES=List.of("prismarch","azure_dragon","eclipse_seraph");
    final NavigationMap map=NavigationMap.load(Path.of("maps/island.nav"));
    final World world=new World(Map.of("island",map));
    final PlayerStore store;
    final MonsterPopulation pop=BossArena.create(map);
    final Battle battle=new Battle(world,"island",pop);
    final List<Battle.Hero> team=new ArrayList<>();

    BossTest(Path file) throws Exception {
        store=new PlayerStore(file);
        battle.step(0);
    }
    static void check(boolean ok,String message) {
        if(!ok) throw new AssertionError(message);
    }
    Battle.Mob boss(String name) {
        return battle.mobs.values().stream().filter(m->m.species.equals(name)).findFirst().orElseThrow();
    }
    void pair(String name,int tier) throws Exception {
        var boss=boss(name);
        var sites=map.reachableGround().stream()
            .filter(p->Battle.distance(p,boss.point)>3 && Battle.distance(p,boss.point)<7)
            .filter(p->world.clear("island",p,boss.point))
            .sorted(Comparator.comparingDouble(p->Battle.distance(p,boss.point))).toList();
        check(sites.size()>2,"No approach "+name);
        for(int i=0;i<2;i++) {
            String user=name+"_"+tier+"_"+i;
            int id=store.list(store.authenticate(user,"arena_test",true)).getFirst().id();
            var point=i==0?sites.getFirst():sites.getLast();
            store.travel(id,"town","island",point);
            check(world.restore(id,"island",new MovementState.Location(point,point,0))==World.Result.SPAWNED,"Spawn");
            var bag=new InventoryService.Bag();
            for(String key:List.of(i==0?"longsword":"great_bow","plate_helmet","plate_chestplate","leather_pants","plate_boots")) {
                var slot=InventoryService.GEAR.getAsJsonObject(key).get("slot").getAsString();
                bag.slots.put(slot,bag.mint(key,tier,1));
            }
            store.inventory(id,InventoryService.JSON.toJson(bag));
            var h=new Battle.Hero(id,new InventoryService(id,world,store));
            battle.heroes.put(id,h);
            team.add(h);
        }
    }

    void fight(String name,int tier) throws Exception {
        pair(name,tier);
        var boss=boss(name);
        for(var h:team) battle.select(h,boss.id);
        int[] hits=new int[2];
        int received=0,phases=0,damage=0;
        for(int tick=1;tick<=18000;tick++) {
            for(var h:team) world.advance(h.id,tick);
            pop.advance(tick,team.stream().filter(h->h.hp>0).map(h->world.snapshot(h.id)).toList());
            if(tick%5!=0) continue;
            battle.step(tick);
            for(var h:team) {
                if(h.cast!=null || h.hp<=0 || boss.hp<=0) continue;
                if(h.count("execution_window")>0 || h.count("trained_shot")>=3) battle.use(h,1);
                else if(tick%100==0 && h.count("guardian_shield")==0) battle.use(h,4);
            }
            for(Object raw:battle.events) {
                var e=(List<?>)raw;
                if(e.get(0).equals("hit") && e.get(2).equals(boss.id))
                    for(int i=0;i<2;i++) if(e.get(1).equals(team.get(i).id)) hits[i]++;
                if(e.get(0).equals("hurt") && e.get(1).equals(boss.id)) { received++; damage+=(int)e.get(4); }
                if(e.get(0).equals("swing") && e.get(1).equals(boss.id) && boss.hp*2<=boss.original) phases++;
            }
            battle.events.clear();
            if(boss.hp==0 || tick==18000) {
                System.out.printf("%s T%d %.2fs hits=%s incoming=%d secondPhase=%d damage=%d remaining=%d%n",
                    name,tier,tick*.01,Arrays.toString(hits),received,phases,damage,boss.hp);
                check(boss.hp==0 && hits[0]>0 && hits[1]>0,"Incomplete fight "+name);
                check(team.stream().filter(h->h.loot).count()==1,"Reward ownership");
                check(team.stream().allMatch(h->h.target==0),"Stale target");
                return;
            }
        }
    }
    void frost() throws Exception {
        pair("azure_dragon",6);
        var a=team.getFirst();
        var b=team.getLast();
        var centre=battle.pos(a);
        var outside=battle.pos(b);
        var ice=new Battle.Mob(new MonsterPopulation.View(9999,"rimefang",centre,a.id));
        ice.point=centre;
        ice.target=a.id;
        battle.mobs.put(ice.id,ice);
        world.despawn(b.id);
        world.restore(b.id,"island",new MovementState.Location(centre,centre,0));
        battle.now=5;
        battle.turn(ice);
        var cast=battle.frame(a).monsters().get(ice.id).windup();
        check(cast.end()==105 && cast.equals(battle.frame(b).monsters().get(ice.id).windup()),"Shared frost windup");
        int first=a.hp,second=b.hp;
        battle.now=104;
        battle.turn(ice);
        check(first==a.hp && second==b.hp,"Early frost");
        battle.now=105;
        battle.turn(ice);
        var release=List.of("frost_wave",ice.id,a.id,"rimefang",105L);
        check(a.hp<first && b.hp<second && battle.frame(a).events().contains(release)
            && battle.frame(b).events().contains(release),"Shared frost release");
        battle.events.clear();
        battle.now=325;
        battle.turn(ice);
        world.despawn(b.id);
        world.restore(b.id,"island",new MovementState.Location(outside,outside,0));
        first=a.hp;
        second=b.hp;
        battle.now=425;
        battle.turn(ice);
        check(a.hp<first && b.hp==second,"Dodge frost");
        battle.now=645;
        battle.turn(ice);
        check(ice.impact==745,"Missing third cast");
        battle.apply(ice,"bonk_stun",1,1,1,a.id,150);
        battle.events.clear();
        battle.now=745;
        battle.turn(ice);
        check(ice.impact==0 && battle.events.isEmpty(),"Stunned frost");
        System.out.println("Shared Rimefang windup, eruption, dodge and stun passed");
    }

    void actions() throws Exception {
        pair("prismarch",6);
        var boss=boss("prismarch");
        var melee=team.getFirst();
        var archer=team.getLast();
        var centre=battle.anchor(boss);
        var clear=map.reachableGround().stream().filter(p->Battle.distance(p,centre)>3.5 &&
                Battle.distance(p,centre)<5 && world.clear("island",p,centre)).findFirst().orElseThrow();
        var source=new NavigationMap.Point(centre.x()+(clear.x()-centre.x())/3,
                centre.y()+(clear.y()-centre.y())/3,centre.height());
        source=map.point(map.nearest(source,500,500));
        world.despawn(melee.id);
        world.restore(melee.id,"island",new MovementState.Location(source,source,0));
        boss.hp=boss.max=boss.original=10000;
        battle.select(melee,boss.id);
        battle.select(archer,boss.id);
        for(int i=1;i<=3;i++) {
            battle.now=i*150;
            battle.use(melee,0);
            battle.use(archer,0);
            if(i==3) {
                battle.use(melee,1);
                battle.use(archer,1);
            }
            battle.now+=90;
            battle.turn(melee);
            battle.turn(archer);
            check(melee.count("measured_swing")==i%3,"Longsword must proc on third attack");
            check(archer.count("trained_shot")==i && archer.speed()==105+5*i,"Trained Shot speed");
        }
        check(melee.cast!=null && archer.cast!=null && melee.cast.slot()==1 && archer.cast.slot()==1,
                "Skill during auto attack lost");
        int before=boss.hp;
        battle.now+=100;
        battle.turn(melee);
        battle.turn(archer);
        check(melee.count("execution_window")==0 && archer.count("confident_shot")==3 &&
                archer.count("trained_shot")==0 && boss.hp<before,"Combo failed");
        battle.now+=100;
        battle.use(archer,0);
        before=boss.hp;
        battle.cancel(archer);
        battle.now+=100;
        battle.turn(archer);
        check(boss.hp==before && archer.cast==null,"Canceled shot landed");
        var gear=new InventoryService.Bag();
        gear.slots.put("main_hand",gear.mint("mace",3,1));
        gear.slots.put("off_hand",gear.mint("aspis",3,1));
        melee.bag.install(gear);
        melee.equip(0);
        melee.cooldown.clear();
        battle.use(melee,2);
        check(melee.cast!=null,"Shield slam rejected");
        battle.now=melee.cast.end();
        boss.target=melee.id;
        boss.nextAttack=battle.now;
        battle.turn(boss);
        var warning=battle.frame(melee).monsters().get(boss.id).windup();
        check(warning!=null && warning.victim()==melee.id && warning.end()==battle.now+boss.delay &&
                warning.reach()==boss.reach+boss.radius &&
                warning.equals(battle.frame(archer).monsters().get(boss.id).windup()),"Missing shared attack warning");
        battle.finish(melee);
        battle.turn(boss);
        check(battle.frame(melee).monsters().get(boss.id).windup()==null &&
                battle.frame(archer).monsters().get(boss.id).windup()==null &&
                battle.events.stream().anyMatch(e->((List<?>)e).getFirst().equals("broken")),"Stale warning after slam");
        check(boss.count("aspis_stun")==1,"No stun");
        for(int t=1;t<=25;t++) pop.advance(battle.now+t,List.of(world.snapshot(melee.id)));
        var end=pop.snapshot().stream().filter(m->m.id()==boss.id).findFirst().orElseThrow().position();
        check(Battle.distance(end,centre)>1.5 && Battle.distance(end,centre)<3.1 &&
                Battle.distance(end,source)>Battle.distance(centre,source),"Stun swallowed knockback");
        System.out.println("Queued combos, cancellation and knockback during stun passed");
    }

    public static void main(String[] args) throws Exception {
        if(args.length==1 && args[0].equals("--fixtures")) {
            Path dir=Files.createTempDirectory(Path.of("build"),"boss-live-");
            var fixture=new BossTest(dir.resolve("mmo3d.sqlite"));
            for(var name:BOSSES) fixture.pair(name,6);
            var grave=NavigationMap.load(Path.of("maps/graveyard.nav"));
            var approach=grave.reachableGround().stream().min(Comparator.comparingDouble(
                p->Math.hypot(p.x()+37750,p.y()+29500))).orElseThrow();
            for(int i=0;i<2;i++) {
                int id=fixture.store.list(fixture.store.authenticate("rimefang_6_"+i,"arena_test",true)).getFirst().id();
                fixture.store.travel(id,"town","graveyard",approach);
            }
            for(String key:List.of("loop_staff","mace")) {
                int id=fixture.store.list(fixture.store.authenticate("test_"+key,"arena_test",true)).getFirst().id();
                var bag=new InventoryService.Bag();
                bag.slots.put("main_hand",bag.mint(key,3,1));
                if(key.equals("mace")) bag.slots.put("off_hand",bag.mint("aspis",3,1));
                fixture.store.inventory(id,InventoryService.JSON.toJson(bag));
            }
            System.out.println(dir);
            return;
        }
        Path dirActions=Files.createTempDirectory(Path.of("build"),"actions-");
        Path file=dirActions.resolve("test.sqlite");
        try { new BossTest(file).actions(); new BossTest(file).frost(); }
        finally { Files.deleteIfExists(file); Files.delete(dirActions); }
        for(var name:BOSSES) for(int tier:new int[]{3,6}) {
            var dir=Files.createTempDirectory(Path.of("build"),"boss-test-");
            var db=dir.resolve("test.sqlite");
            try { new BossTest(db).fight(name,tier); }
            finally { Files.deleteIfExists(db); Files.delete(dir); }
        }
    }
}
