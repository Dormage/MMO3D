package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import java.nio.file.*;
import java.util.*;

public final class BattleTest {
    static void check(boolean ok,String message) { if(!ok) throw new AssertionError(message); }

    public static void main(String[] args) throws Exception {
        Path dir=Files.createTempDirectory(Path.of("build"),"battle-");
        Path db=dir.resolve("test.sqlite");
        try {
            var store=new PlayerStore(db);
            int id=store.list(store.authenticate("Battler","sample",true)).getFirst().id();
            var map=NavigationMap.load(Path.of("maps/island.nav"));
            var world=new World(Map.of("island",map));
            world.spawn(id,"island");
            for(String species:List.of("golem1","golem2","golem3")) {
                var boss=new Battle.Mob(new MonsterPopulation.View(1,species,map.spawn(),0));
                check(boss.hp==180 && boss.basic.equals("rattle_t5") && boss.skill.equals("bonk_t5"),"Missing build "+species);
            }
            var bag=new InventoryService(id,world,store);
            var pop=MonsterPopulation.load(world).get("island");
            var battle=new Battle(world,"island",pop);
            battle.step(1);
            var h=new Battle.Hero(id,bag);
            battle.heroes.put(id,h);
            var m=battle.mobs.values().stream().filter(x->x.species.equals("prismarch")).findFirst().orElseThrow();
            battle.select(h,m.id);
            battle.use(h,1);
            check(h.cast==null && h.cooldown.isEmpty(),"Remote hit");
            world.despawn(id);
            var point=battle.anchor(m);
            world.restore(id,"island",new MovementState.Location(point,point,0));
            battle.select(h,m.id); // The new outer court is beyond targeting range from spawn.
            battle.use(h,0);
            check(h.cast!=null,"Missing auto attack");
            battle.cancel(h);
            check(h.cast==null && h.target==0,"Cancel");
            int casts=0;
            for(var gear:InventoryService.GEAR.entrySet()) {
                var definition=gear.getValue().getAsJsonObject();
                String slot=definition.get("slot").getAsString();
                int index=Arrays.asList(Battle.SLOTS).lastIndexOf(slot);
                if(index<0 || !definition.getAsJsonObject("tiers").getAsJsonObject("1").has("skill")) continue;
                for(int tier=1;tier<=6;tier++) {
                    var item=new InventoryService.Item(999,gear.getKey(),tier,1,InventoryService.definition(gear.getKey(),tier));
                    for(int i=index==1?0:index;i<=index;i+=index) {
                        h=new Battle.Hero(id,bag);
                        h.worn.put(slot,item);
                        battle.heroes.put(id,h);
                        h.target=m.id;
                        battle.events.clear();
                        m.effects.clear();
                        m.max=m.hp=m.original=100000;
                        world.despawn(id);
                        world.restore(id,"island",new MovementState.Location(point,point,0));
                        battle.use(h,i);
                        if(h.cast!=null) {
                            battle.now=h.cast.end();
                            battle.finish(h);
                        }
                        check(battle.events.stream().anyMatch(e->e.toString().startsWith("[resolve,")),"Unresolved "+h.action(i));
                        if(i!=0) {
                            int before=battle.events.size();
                            battle.use(h,i);
                            check(before==battle.events.size(),"Cooldown bypass");
                        }
                        casts++;
                    }
                }
            }
            check(casts==300,"Missing catalog coverage "+casts);
            h=new Battle.Hero(id,bag);
            battle.heroes.put(id,h);
            battle.buff(h,"guardian_shield",1,100,100);
            int hp=h.hp;
            battle.incoming(m,h);
            check(h.hp==hp && h.count("guardian_shield")==100-m.power,"Shield");
            h.hp=1;
            h.effects.clear();
            battle.incoming(m,h);
            check(h.hp==0 && !world.snapshot(id).moving(),"Death");
            battle.now=h.revive;
            battle.turn(h);
            check(h.hp==h.max && Battle.distance(battle.pos(h),map.spawn())<1,"Revive");
            m.hp=1;
            battle.hit(h,m,5);
            String first=bag.snapshot("");
            battle.hit(h,m,5);
            check(first.equals(bag.snapshot("")) && h.loot && first.contains("prism_shard"),"Duplicate loot");
            check(new InventoryService(id,world,store).snapshot("").equals(first),"Lost loot");
            for(var monster:battle.mobs.values()) {
                if(monster.basic.isEmpty()) continue;
                var home=battle.anchor(monster);
                world.despawn(id);
                world.restore(id,"island",new MovementState.Location(home,home,0));
                h.hp=h.max;
                h.effects.clear();
                monster.target=id;
                battle.turn(monster);
                check(monster.pending.equals(monster.skill) && monster.impact>battle.now,"Monster skill");
                battle.now=monster.impact;
                battle.turn(monster);
                check(h.hp<h.max,"Monster damage "+monster.species);
                battle.now=monster.nextAttack;
                battle.turn(monster);
                check(monster.pending.equals(monster.basic),"Monster cooldown "+monster.species);
                battle.now=monster.impact;
                battle.turn(monster);
                check(h.hp>0,"Unexpected kill");
            }
            world.revive(id);
            h.effects.clear();
            int peer=store.list(store.authenticate("Sparring","sample",true)).getFirst().id();
            world.spawn(peer,"island");
            var other=new Battle.Hero(peer,new InventoryService(peer,world,store));
            battle.heroes.put(peer,other);
            battle.select(h,-peer);
            check(h.target==0,"Uninvited player attack");
            battle.challenge(h,peer);
            battle.answer(h,peer,true);
            check(!h.active(),"Challenger accepted own invitation");
            battle.now+=1501;
            battle.turn(h);
            check(h.opponent==0 && !other.invited,"Expired duel");
            battle.challenge(h,peer);
            battle.answer(other,id,true);
            check(other.active() && h.target==-peer && other.target==-id,"Duel acceptance");
            h.hp=1;
            battle.duelHit(other,h,100,false);
            check(!h.active() && h.hp==h.max && other.hp==other.max && h.target==0,"Duel reset");
            battle.challenge(h,peer);
            battle.answer(other,id,true);
            world.despawn(peer);
            var far=map.reachableGround().stream().filter(x->Battle.distance(map.spawn(),x)>32).findFirst().orElseThrow();
            world.restore(peer,"island",new MovementState.Location(far,far,0));
            battle.turn(other);
            check(!h.active() && !other.active(),"Duel leash");
            h.hp=80;
            h.cooldown.put(1L,battle.now+500);
            store.save(Map.of(id,world.location(id)),Map.of(id,h.save(battle.now)));
            var restored=new Battle.Hero(id,bag);
            restored.restore(new PlayerStore(db).combat(id),0);
            check(restored.hp==80 && restored.cooldown.get(1L)>0,"Relog state");
            System.out.println("Duel consent, expiry, defeat, leash and combat persistence passed");
            System.out.println("Combat passed: "+casts+" tier actions, range, cancel, cooldown, shield, revive, single persisted reward");
        } finally {
            Files.deleteIfExists(db);
            Files.delete(dir);
        }
    }
}
