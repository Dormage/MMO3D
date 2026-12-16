package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import java.nio.file.*;
import java.util.*;
import static com.example.mmo.application.BattleTest.check;

public final class KharozTest {
    public static void main(String[] args) throws Exception {
        fight("desert","kharoz","sun_seal","eclipse_nova");
        fight("sobioor","vorrakh","sun_seal","eclipse_nova");
        fight("ruins2","veyl","blood_contract","shared_tithe");
    }

    static void fight(String region,String species,String effect,String nova) throws Exception {
        Path dir=Files.createTempDirectory(Path.of("build"),"court-");
        try {
            var store=new PlayerStore(dir.resolve("boss.sqlite"));
            var map=NavigationMap.load(Path.of("maps",region+".nav"));
            var world=new World(Map.of(region,map));
            var pop=MonsterPopulation.load(world).get(region);
            var battle=new Battle(world,region,pop);
            battle.step(0);
            var boss=battle.mobs.values().stream().filter(m->m.species.equals(species)).findFirst().orElseThrow();
            var players=new ArrayList<Battle.Hero>();
            for(String weapon:List.of("longsword","great_bow")) {
                int id=store.list(store.authenticate(weapon,"arena_test",true)).getFirst().id();
                var point=boss.point;
                store.travel(id,"town",region,point);
                world.restore(id,region,new MovementState.Location(point,point,0));
                OssivarTest.equip(store,id,weapon);
                var h=new Battle.Hero(id,new InventoryService(id,world,store));
                battle.heroes.put(id,h);
                players.add(h);
            }
            var solo=players.getFirst();
            battle.hit(solo,boss,99999);
            battle.now=100;
            battle.hit(solo,boss,99999);
            battle.hit(players.getLast(),boss,99999,false);
            check(boss.wardOwner==solo.id && boss.hp==boss.original*2/3,"Solo or periodic damage bypass");
            for(var h:players)
                check(battle.frame(h).monsters().get(boss.id).effects().get(effect).end==650,"Shared ward");
            battle.step(700);
            check(boss.wardOwner==0 && boss.hp==boss.original,"Failed ward reset");
            int seals=0;
            var attacks=new HashSet<String>();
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
                for(var event:battle.events) if(event instanceof List<?> row && row.get(0).equals("monster_impact"))
                    attacks.add((String)row.get(3));
                battle.events.clear();
            }
            check(boss.hp==0 && seals==3,"Group fight failed hp="+boss.hp+" seals="+seals);
            check(players.stream().anyMatch(h->h.loot),"No loot");
            check(attacks.containsAll(List.of(species,nova)),"Missing attacks "+attacks);
            System.out.println(species+" solo lock, seal reset, both attacks and pair kill passed at "+battle.now);
        } finally {
            try(var paths=Files.list(dir)) {
                for(var path:paths.toList()) Files.delete(path);
            }
            Files.delete(dir);
        }
    }
}
