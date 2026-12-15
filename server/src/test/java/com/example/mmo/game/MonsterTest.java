package com.example.mmo.game;

import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.game.navigation.MovementPathfinder;
import java.nio.file.Files;
import com.example.mmo.game.navigation.NavigationMap.Point;
import java.nio.file.Path;
import java.util.*;

public final class MonsterTest {
    static void check(boolean value,String reason) {
        if(!value) throw new AssertionError(reason);
    }
    static World.Snapshot player(int id,String region,Point position) {
        return new World.Snapshot(id,region,position,MovementOwner.NONE,0,0,false);
    }
    record Pack(String region,int count,int sites) {}
    static void checkPools(Map<String,NavigationMap> maps, World world) throws Exception {
        var packs=Map.of("dune_reaver",new Pack("desert",20,30),
                "golem1",new Pack("desert",3,8),"golem2",new Pack("desert",3,8),"golem3",new Pack("desert",3,8),
                "ice_queen",new Pack("island",5,8),"aetherling",new Pack("island",8,10),
                "vampire_countess",new Pack("graveyard",5,10),"rimefang",new Pack("graveyard",1,3),
                "crystal_serpent",new Pack("graveyard",8,12),"crystal_crocodile",new Pack("graveyard",8,12));
        var sites=com.google.gson.JsonParser.parseString(Files.readString(Path.of("../data/monster_sites.json"))).getAsJsonObject();
        var populations=MonsterPopulation.load(world);
        for(var e:packs.entrySet()) {
            var key=e.getKey();
            var pack=e.getValue();
            var map=maps.get(pack.region);
            var paths=new MovementPathfinder(map);
            var allowed=new HashSet<Point>();
            for(var raw:sites.getAsJsonArray(key)) {
                var pair=raw.getAsJsonArray();
                var point=new Point((int)(1000*pair.get(0).getAsDouble()),(int)(1000*pair.get(1).getAsDouble()),0);
                int cell=map.uniqueSurface(point.horizontal());
                check(!paths.findPath(map.nearest(map.spawn(),750,500),cell,map.size()*4).isEmpty(),"No path to "+key);
                allowed.add(map.point(cell));
                if(pack.region.equals("desert")) check(point.y()>58000,"Inside Bazaar");
                if(key.equals("ice_queen")) check(point.y()>25000,"Queen too far north");
            }
            check(allowed.size()==pack.sites,"Site count "+key);
            for(var region:populations.entrySet()) {
                var population=region.getValue();
                var live=population.snapshot().stream().filter(m->m.species().equals(key)).toList();
                if(!region.getKey().equals(pack.region)) {
                    check(live.isEmpty(),"Wrong region "+key);
                    continue;
                }
                check(live.size()==pack.count && live.stream().allMatch(m->allowed.contains(m.position())), "Spawn "+key);
            }
        }
        // Kill whole packs at once to exercise reservation of distinct sites.
        for(var region:populations.entrySet()) {
            var population=region.getValue();
            var before=population.snapshot();
            for(var mob:before) if(packs.containsKey(mob.species())) check(population.died(mob.id(),1),"Death");
            population.advance(6001,List.of());
            var after=population.snapshot();
            check(after.size()==before.size(),"Respawn count "+region.getKey());
            var occupied=new HashSet<Point>();
            for(var m:after) check(occupied.add(m.position()),"Respawn collision");
        }
        System.out.println("Regional pack counts, site routes and simultaneous respawns passed");
    }
    public static void main(String[] args) throws Exception {
        var maps=new HashMap<String,NavigationMap>();
        for(var region:Regions.ALL) maps.put(region,NavigationMap.load(Path.of("maps",region+".nav")));
        var all=MonsterPopulation.load(new World(maps));
        checkPools(maps,new World(maps));
        check(all.size()==4,"Missing populations");
        for(var entry:all.entrySet()) {
            var population=entry.getValue();
            var initial=population.snapshot();
            int expected=switch(entry.getKey()) { case "island" -> 16; case "wetlands" -> 15; case "graveyard" -> 37; case "desert" -> 29; default -> 0; };
            check(initial.size()==expected,"Count "+entry.getKey());
            var positions=new HashSet<Point>();
            for(var mob:initial) check(positions.add(mob.position()),"Spawn collision");
            boolean moved=false;
            for(int t=1;t<=800;t++) {
                population.advance(t,List.of());
                if(t%10!=0) continue;
                var frame=population.snapshot();
                for(int i=0;i<frame.size();i++) {
                    var p=frame.get(i).position();
                    var home=initial.get(i).position();
                    if(!p.equals(home)) moved=true;
                    check(maps.get(entry.getKey()).nearest(p,500,500)>=0,"Outside navigation");
                }
            }
            check(moved,"No wander");
        }
        var group=new MonsterPopulation.Group("goblin",1,3,6,12,2,new double[]{24,0,-4});
        var pop=new MonsterPopulation(maps.get("island"),new MonsterPopulation.Group[]{group},new Random(7));
        var old=pop.snapshot().getFirst();
        var home=old.position();
        for(int t=1;t<=500;t++) {
            pop.advance(t,List.of(player(7,"town",home)));
            var mob=pop.snapshot().getFirst();
            check(mob.target()==0 && mob.position().horizontal().distanceSquared(home.horizontal())<=9000000L,"Wander or isolation");
        }
        var here=pop.snapshot().getFirst().position();
        var prey=player(4,"island",here);
        for(int t=501;t<=550;t++) pop.advance(t,List.of(prey));
        check(pop.snapshot().getFirst().target()==4,"Acquire");
        for(int t=551;t<=750;t++) pop.advance(t,List.of(player(4,"island",home)));
        check(pop.snapshot().getFirst().target()==4,"Retain");
        for(int t=751;t<=1200;t++) pop.advance(t,List.of(player(4,"island",maps.get("island").spawn())));
        check(pop.snapshot().getFirst().target()==0,"Leash");
        check(pop.died(old.id(),1200) && !pop.died(old.id(),1200),"Duplicate death");
        for(int t=1201;t<1400;t++) pop.advance(t,List.of());
        check(pop.snapshot().isEmpty(),"Premature respawn");
        pop.advance(1400,List.of());
        var fresh=pop.snapshot().getFirst();
        check(fresh.id()!=old.id() && !fresh.position().equals(home) && fresh.target()==0,"Fresh spawn");
        System.out.println("Monster counts, wandering, isolation, aggro, leash and respawn passed");
    }
}
