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
        var outside=map.reachableGround().stream().filter(p->Battle.distance(p,centre)>8 &&
                Battle.distance(p,centre)<10).findFirst().orElseThrow();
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
        var maw=battle.frame(a).monsters().get(ice.id).windup();
        check(maw.end()==525 && maw.equals(battle.frame(b).monsters().get(ice.id).windup()),"Shared maw");
        battle.now=524;
        battle.turn(ice);
        check(first==a.hp && second==b.hp,"Early maw");
        battle.now=525;
        battle.turn(ice);
        var slam=List.of("monster_impact",ice.id,a.id,"winters_maw",525L);
        check(a.hp<first && b.hp==second && battle.frame(b).events().contains(slam),"Dodge maw");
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
        check(melee.cast==null && archer.cast==null,"Execution buffered a rejected skill");
        battle.use(melee,1);
        battle.use(archer,1);
        check(melee.cast!=null && archer.cast!=null && melee.cast.slot()==1 && archer.cast.slot()==1,
                "Skill after execution rejected");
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
        System.out.println("Execution locks and combos, cancellation and knockback during stun passed");
    }

    // Neck tiers deliberately differ from the main hand to catch wrong-tier procs.
    static void builds(PlayerStore store,List<String> cases,boolean twoHanded) throws Exception {
        var slots=List.of("main_hand","off_hand","helmet","chest","legs","boots","ring","ring2","neck","gloves","back");
        var builds=List.of(
            "arming_sword tower_shield plate_helmet plate_chestplate plate_leggings plate_boots ironroot_ring thornsignet_ring sunward_amulet",
            "katana round_shield leather_helmet mail_hauberk leather_pants mail_boots embercoil_ring hollow_moon_ring stormglass_amulet",
            "scimitar kite_shield cloth_hood mail_hauberk cloth_pants plate_boots ashen_oath_ring gilded_moth_ring veilstitch_amulet",
            "flail tower_shield plate_helmet mail_hauberk mail_leggings mail_boots thornsignet_ring deepdelver_ring nullstone_amulet",
            "mace aspis cloth_hood plate_chestplate leather_pants plate_boots brookglass_ring ashen_oath_ring verdant_amulet",
            "waraxe round_shield leather_helmet plate_chestplate cloth_pants mail_boots ironroot_ring gilded_moth_ring sunward_amulet");
        String opponent=builds.getFirst();
        if(twoHanded) builds=List.of(
            "longsword none leather_helmet mail_hauberk leather_pants plate_boots embercoil_ring hollow_moon_ring stormglass_amulet",
            "trident none cloth_hood mail_hauberk leather_pants mail_boots ashen_oath_ring brookglass_ring stormglass_amulet",
            "long_spear none plate_helmet plate_chestplate cloth_pants plate_boots ironroot_ring gilded_moth_ring veilstitch_amulet",
            "scythe none cloth_hood mail_hauberk leather_pants mail_boots brookglass_ring hollow_moon_ring sunward_amulet",
            "great_bow none leather_helmet mail_hauberk cloth_pants plate_boots embercoil_ring ashen_oath_ring veilstitch_amulet",
            "recurve_bow none cloth_hood plate_chestplate leather_pants mail_boots brookglass_ring deepdelver_ring nullstone_amulet",
            "curse_staff none cloth_hood mail_hauberk cloth_pants plate_boots ashen_oath_ring gilded_moth_ring verdant_amulet",
            "loop_staff none leather_helmet mail_hauberk leather_pants mail_boots brookglass_ring deepdelver_ring stormglass_amulet",
            "s_staff none cloth_hood plate_chestplate cloth_pants plate_boots brookglass_ring gilded_moth_ring sunward_amulet");
        for(String build:builds) for(int tier=1;tier<=6;tier++) {
            for(String side:List.of("actor","target")) {
                int id=store.list(store.authenticate(side+cases.size(),"arena_test",true)).getFirst().id();
                var bag=new InventoryService.Bag();
                String[] gear=((side.equals("actor")?build:opponent)+" gloves cape").split(" ");
                for(int i=0;i<slots.size();i++) {
                    if(gear[i].equals("none")) continue;
                    int rank=slots.get(i).equals("neck")?7-tier:tier;
                    bag.slots.put(slots.get(i),bag.mint(gear[i],rank,1));
                }
                store.inventory(id,InventoryService.JSON.toJson(bag));
            }
            cases.add("build "+tier+" "+build);
        }
    }

    public static void main(String[] args) throws Exception {
        if(args.length==1 && List.of("--weapons","--armor","--accessories","--builds","--two-handed","--latency").contains(args[0])) {
            Path dir=Files.createTempDirectory(Path.of("build"),"weapon-live-");
            var store=new PlayerStore(dir.resolve("mmo3d.sqlite"));
            var cases=new ArrayList<String>();
            if(args[0].equals("--latency")) {
                for(int delay:List.of(40,100,175)) for(String weapon:List.of("arming_sword","great_bow","loop_staff","recurve_bow")) {
                    for(String side:List.of("actor","target")) {
                        int id=store.list(store.authenticate(side+cases.size(),"arena_test",true)).getFirst().id();
                        var bag=new InventoryService.Bag();
                        bag.slots.put("main_hand",bag.mint(side.equals("actor")?weapon:"mace",1,1));
                        bag.slots.put("chest",bag.mint("cloth_robe",1,1));
                        bag.slots.put("helmet",bag.mint("cloth_hood",3,1));
                        bag.slots.put("ring",bag.mint("brookglass_ring",2,1));
                        store.inventory(id,InventoryService.JSON.toJson(bag));
                    }
                    cases.add("latency "+delay+" "+weapon);
                }
                Files.write(dir.resolve("cases.txt"),cases);
                System.out.println(dir);
                return;
            }
            if(args[0].equals("--builds") || args[0].equals("--two-handed")) {
                builds(store,cases,args[0].equals("--two-handed"));
                Files.write(dir.resolve("cases.txt"),cases);
                System.out.println(dir);
                return;
            }
            var shields=new ArrayList<String>();
            shields.add("");
            InventoryService.GEAR.entrySet().forEach(entry->{
                if(entry.getValue().getAsJsonObject().get("slot").getAsString().equals("off_hand"))
                    shields.add(entry.getKey());
            });
            for(var entry:InventoryService.GEAR.entrySet()) {
                String weapon=entry.getKey();
                var gear=entry.getValue().getAsJsonObject();
                if(args[0].equals("--accessories")) {
                    if(!gear.get("slot").getAsString().equals("neck")) continue;
                    var rings=InventoryService.GEAR.entrySet().stream()
                            .filter(e->e.getValue().getAsJsonObject().get("slot").getAsString().equals("ring"))
                            .map(e->e.getKey()).sorted().toList();
                    for(int tier=1;tier<=6;tier++) {
                        int offset=(cases.size()/6*2+tier)%rings.size();
                        String left=rings.get(offset),right=rings.get((offset+1)%rings.size());
                        for(String side:List.of("actor","target")) {
                            int id=store.list(store.authenticate(side+cases.size(),"arena_test",true)).getFirst().id();
                            var bag=new InventoryService.Bag();
                            bag.slots.put("main_hand",bag.mint("arming_sword",1,1));
                            if(side.equals("actor")) {
                                bag.slots.put("helmet",bag.mint("cloth_hood",1,1));
                                bag.slots.put("off_hand",bag.mint("round_shield",1,1));
                                bag.slots.put("neck",bag.mint(weapon,tier,1));
                                bag.slots.put("ring",bag.mint(left,tier,1));
                                bag.slots.put("ring2",bag.mint(right,tier,1));
                                bag.slots.put("gloves",bag.mint("gloves",tier,1));
                                bag.slots.put("back",bag.mint("cape",tier,1));
                            }
                            store.inventory(id,InventoryService.JSON.toJson(bag));
                        }
                        cases.add(weapon+" "+tier+" "+left+" "+right);
                    }
                    continue;
                }
                if(args[0].equals("--armor")) {
                    String slot=gear.get("slot").getAsString();
                    int action=java.util.Arrays.asList(Battle.SLOTS).indexOf(slot);
                    if(action<3) continue;
                    for(int tier=1;tier<=6;tier++) {
                        for(String side:List.of("actor","target")) {
                            int id=store.list(store.authenticate(side+cases.size(),"arena_test",true)).getFirst().id();
                            var bag=new InventoryService.Bag();
                            bag.slots.put("main_hand",bag.mint("arming_sword",1,1));
                            if(side.equals("actor")) bag.slots.put(slot,bag.mint(weapon,tier,1));
                            store.inventory(id,InventoryService.JSON.toJson(bag));
                        }
                        cases.add(weapon+" "+tier+" "+action);
                    }
                    continue;
                }
                if(!gear.get("slot").getAsString().equals("main_hand") ||
                        !gear.getAsJsonObject("tiers").getAsJsonObject("1").has("attack")) continue;
                for(String shield:shields) {
                    if(!shield.isEmpty() && !InventoryService.ONE_HAND.contains(weapon)) continue;
                    int index=cases.size();
                    int tier=1+index%6;
                    for(String side:List.of("actor","target")) {
                        int id=store.list(store.authenticate(side+index,"arena_test",true)).getFirst().id();
                        var bag=new InventoryService.Bag();
                        boolean actor=side.equals("actor");
                        bag.slots.put("main_hand",bag.mint(actor?weapon:"arming_sword",actor?tier:1,1));
                        if(actor && !shield.isEmpty()) bag.slots.put("off_hand",bag.mint(shield,tier,1));
                        store.inventory(id,InventoryService.JSON.toJson(bag));
                    }
                    cases.add(weapon+" "+tier+" "+(shield.isEmpty()?"none":shield));
                }
            }
            Files.write(dir.resolve("cases.txt"),cases);
            System.out.println(dir);
            return;
        }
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
            for(String key:List.of("loop_staff","mace","curse_staff","s_staff","katana")) {
                int id=fixture.store.list(fixture.store.authenticate("test_"+key,"arena_test",true)).getFirst().id();
                var bag=new InventoryService.Bag();
                bag.slots.put("main_hand",bag.mint(key,key.equals("curse_staff")?6:3,1));
                bag.slots.put("boots",bag.mint("leather_boots",3,1));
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
