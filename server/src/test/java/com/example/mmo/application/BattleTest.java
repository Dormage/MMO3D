package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import java.nio.file.*;
import java.util.*;

public final class BattleTest {
    static void check(boolean ok,String message) { if(!ok) throw new AssertionError(message); }

    static void priorities(Battle battle, Battle.Hero h, Battle.Mob mob) {
        var world=battle.world;
        var origin=battle.pos(h);
        var map=world.map("island");
        var goal=map.reachableGround().stream().filter(p->Battle.distance(p,origin)>4 &&
                Battle.distance(p,origin)<5 && world.clear("island",origin,p)).findFirst().orElseThrow();
        var bag=new InventoryService.Bag();
        bag.slots.put("main_hand",bag.mint("loop_staff",1,1));
        bag.slots.put("boots",bag.mint("leather_boots",1,1));
        bag.slots.put("off_hand",bag.mint("tower_shield",1,1));
        h.bag.install(bag);
        h.equip(0);
        battle.now=500;
        check(battle.move(h,goal.horizontal(),500),"Move before shield");
        battle.use(h,2);
        check(!world.snapshot(h.id).moving() && h.count("tower_wall")>0,"Shield must stop walking");
        check(battle.move(h,goal.horizontal(),501),"Move during GCD");
        battle.use(h,2);
        check(world.snapshot(h.id).moving(),"Rejected skill stopped walking");
        battle.select(h,mob.id);
        battle.now=600;
        battle.use(h,1);
        check(h.cast!=null && !h.executing(600),"Missing cast windup");
        check(!battle.move(h,new WorldPosition(900000,900000),601) && h.cast!=null,"Invalid move canceled windup");
        check(battle.move(h,goal.horizontal(),602) && h.cast==null && h.target==mob.id,"Windup cancel lost target");
        battle.turn(h);
        check(world.snapshot(h.id).moving(),"Auto-attack stole manual movement");
        battle.use(h,1);
        check(h.cast!=null && !world.snapshot(h.id).moving(),"Windup cancel consumed cooldown");
        long impact=h.cast.end();
        check(!battle.move(h,goal.horizontal(),h.executionAt) && h.cast!=null,"Movement broke execution");
        battle.now=impact;
        battle.turn(h);
        check(h.cast==null && h.cooldown.containsKey(h.worn.get("main_hand").uid()),"No cooldown");
        battle.now=h.cooldown.get(h.worn.get("main_hand").uid())+1;
        battle.use(h,1);
        check(h.cast!=null,"Missing interrupt fixture");
        battle.interrupt(h);
        check(h.cast==null && h.cooldown.get(h.worn.get("main_hand").uid())>battle.now,"Enemy interrupt free");
        battle.now=h.cooldown.get(h.worn.get("main_hand").uid())+1;
        check(battle.use(h,1),"Execution boundary fixture");
        battle.now=h.executionAt;
        long deadline=battle.now+h.cooldown(Battle.value(Battle.BOOK.getAsJsonObject(h.cast.key()),"cooldown_ms"));
        battle.interrupt(h);
        check(h.cast==null && h.cooldown.get(h.worn.get("main_hand").uid())==deadline,"Free cast on execution boundary");
        check(battle.move(h,goal.horizontal(),battle.now+100),"New direction rejected");
        battle.use(h,6);
        check(Battle.distance(battle.pos(h),goal)<2.6,"Dash ignored new direction");
        battle.now+=200;
        battle.apply(h,"nature_root",1,1,1,-mob.id,120);
        check(!battle.move(h,origin.horizontal(),battle.now) && !battle.use(h,6),"Root allowed movement");
        battle.knockback(h,battle.pos(h));
        check(h.rooted(),"Zero displacement broke root");
        battle.apply(h,"displacement_immune",1,1,1,h.id,50);
        battle.knockback(h,goal);
        check(h.rooted(),"Immune push broke root");
        h.take("displacement_immune");
        battle.apply(h,"aspis_stun",1,1,1,-mob.id,100);
        check(!battle.use(h,0) && !battle.move(h,origin.horizontal(),battle.now),"Stun allowed action");
        battle.knockback(h,goal);
        check(h.count("nature_root")==0 && h.controlled() && world.snapshot(h.id).owner()==MovementOwner.FORCED,
                "Knockback must clear root but preserve stun");
        h.take("aspis_stun");
        world.relocate(h.id,origin);
        mob.clearEffects(); // Remove the previous firebolt burn before measuring curse ticks.
        for(int t=1;t<=6;t++) {
            int hp=mob.hp;
            String key="curse_t"+t;
            var attack=new Battle.Cast(0,key,mob.id,battle.now,battle.now);
            battle.strike(h,mob,attack,Battle.BOOK.getAsJsonObject(key));
            battle.now+=150;
            battle.strike(h,mob,attack,Battle.BOOK.getAsJsonObject(key));
            var dot=mob.sourced.get(new Battle.SourceEffect("curse_dot",h.id));
            check(mob.hp==hp && dot.count==4+4*t && dot.end==battle.now+2500,"Curse refresh "+t);
            battle.now+=150;
            battle.effects(mob);
            check(hp-mob.hp==4+4*t+h.stat("attack_power")*(t+1)/20,"Curse tick "+t);
            battle.apply(mob,"curse_dot",1,4,50,h.id+1,0);
            check(mob.sourced.size()==2 && dot.count==4+4*t,"Curse source collision");
            mob.sourced.clear();
            mob.hp=hp;
        }
        System.out.println("Curse tiers, root, stun and knockback passed");
        System.out.println("Shield, rejected inputs, cast phases, interruption and immediate dash passed");
    }
    public static void main(String[] args) throws Exception {
        Path dir=Files.createTempDirectory(Path.of("build"),"battle-");
        Path db=dir.resolve("test.sqlite");
        try {
            var store=new PlayerStore(db);
            int id=store.list(store.authenticate("Battler","sample",true)).getFirst().id();
            var map=NavigationMap.load(Path.of("maps/island.nav"));
            var world=new World(Map.of("island",map));
            world.spawn(id,"island");
            var herald=new Battle.Mob(new MonsterPopulation.View(3,"pyre_herald",map.spawn(),0));
            check(herald.hp==155 && herald.delay==135 && herald.skill.equals("firebolt_t4"),"Missing Pyre Herald build");
            var slagback=new Battle.Mob(new MonsterPopulation.View(2,"slagback",map.spawn(),0));
            check(slagback.hp==175 && slagback.delay==65 && !slagback.skill.isEmpty(),"Missing Slagback build");
            var cindermaw=new Battle.Mob(new MonsterPopulation.View(1,"cindermaw",map.spawn(),0));
            check(cindermaw.hp==260 && cindermaw.basic.equals("rattle_t5") && cindermaw.skill.equals("bonk_t5"),"Missing Cindermaw build");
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
            priorities(battle,h,m);
            WeaponParityTest.run(battle,h);
            bag=new InventoryService(id,world,store);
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
                        m.clearEffects();
                        m.max=m.hp=m.original=100000;
                        world.despawn(id);
                        world.restore(id,"island",new MovementState.Location(point,point,0));
                        var destination=map.spawn().horizontal();
                        check(battle.move(h,destination,battle.now),"Start moving "+h.action(i));
                        battle.use(h,i);
                        check(!world.snapshot(id).moving(),"Did not stop movement "+h.action(i));
                        if(h.cast!=null) {
                            var row=Battle.BOOK.getAsJsonObject(h.action(i));
                            if(Battle.value(row,"cast_time_ms")>0) {
                                check(battle.move(h,destination,battle.now) && h.cast==null &&
                                        h.cooldown.isEmpty() && h.target==m.id,"Cancel windup "+h.action(i));
                                battle.use(h,i);
                            }
                            if(Battle.value(row,"execution_time_ms")>0)
                                check(!battle.move(h,destination,h.executionAt) && h.cast!=null,"Locked execution "+h.action(i));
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
            h.clearEffects();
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
                h.clearEffects();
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
            h.clearEffects();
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
            battle.now+=299;
            battle.duelHit(other,h,100,false);
            check(h.hp==1 && !battle.use(other,0) && !battle.use(h,0),"Duel countdown");
            battle.now++;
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
