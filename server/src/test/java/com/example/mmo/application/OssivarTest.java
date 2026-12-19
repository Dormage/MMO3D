package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import java.nio.file.*;
import java.util.*;
import static com.example.mmo.application.BattleTest.check;

public final class OssivarTest {
    public static void equip(PlayerStore store,int id,String weapon,String... accessories) throws Exception {
        var bag=new InventoryService.Bag();
        var gear=new ArrayList<>(List.of(weapon,"plate_helmet","plate_chestplate","leather_pants","plate_boots"));
        gear.addAll(List.of(accessories));
        for(String key:gear) {
            var slot=InventoryService.GEAR.getAsJsonObject(key).get("slot").getAsString();
            bag.slots.put(slot,bag.mint(key,6,1));
        }
        store.inventory(id,InventoryService.JSON.toJson(bag));
    }
    public static void main(String[] args) throws Exception {
        Path dir=Files.createTempDirectory(Path.of("build"),"court-");
        try {
            var store=new PlayerStore(dir.resolve("boss.sqlite"));
            var map=NavigationMap.load(Path.of("maps/wetlands.nav"));
            var world=new World(Map.of("wetlands",map));
            var pop=MonsterPopulation.load(world).get("wetlands");
            var battle=new Battle(world,"wetlands",pop);
            battle.step(0);
            var boss=battle.mobs.values().stream().filter(m->m.species.equals("ossivar")).findFirst().orElseThrow();
            var players=new ArrayList<Battle.Hero>();
            for(String weapon:List.of("longsword","great_bow")) {
                int id=store.list(store.authenticate(weapon,"arena_test",true)).getFirst().id();
                var point=boss.point;
                store.travel(id,"town","wetlands",point);
                world.restore(id,"wetlands",new MovementState.Location(point,point,0));
                equip(store,id,weapon);
                var h=new Battle.Hero(id,new InventoryService(id,world,store));
                battle.heroes.put(id,h);
                players.add(h);
            }
            var solo=players.getFirst();
            battle.hit(solo,boss,99999);
            battle.now=100;
            battle.hit(solo,boss,99999);
            battle.hit(players.getLast(),boss,99999,false);
            check(solo.controlled() && boss.hp==boss.original*2/3,"Solo or periodic damage bypass");
            for(var h:players)
                check(battle.frame(h).heroes().get(solo.id).effects().get("bone_prison").end==700,"Shared prison");
            battle.step(700);
            check(!solo.controlled() && boss.hp==boss.original,"Failed prison reset");
            int seals=0;
            for(int tick=701;tick<=18700 && boss.hp>0;tick++) {
                for(var h:players) world.advance(h.id,tick);
                pop.advance(tick,players.stream().filter(h->h.hp>0).map(h->world.snapshot(h.id)).toList());
                if(tick%5!=0) continue;
                battle.step(tick);
                seals=Math.max(seals,boss.seals);
                for(var h:players) {
                    if(h.hp<=0 || h.controlled() || boss.hp<=0) continue;
                    if(h.target==0) battle.select(h,boss.id);
                    if(h.cast==null && (h.count("execution_window")>0 || h.count("trained_shot")>=3)) battle.use(h,1);
                    else if(tick%100==0) battle.use(h,4);
                }
                battle.events.clear();
            }
            check(boss.hp==0 && seals==3,"Group fight failed hp="+boss.hp+" seals="+seals);
            check(players.stream().anyMatch(h->h.loot),"No loot");
            System.out.println("Ossivar solo lock, shared prison, timeout and three T6 pair rescues passed at "+battle.now);
        } finally {
            try(var paths=Files.list(dir)) {
                for(var path:paths.toList()) Files.delete(path);
            }
            Files.delete(dir);
        }
    }
}
