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
        var packs=new HashMap<>(Map.of("dune_reaver",new Pack("desert",20,30),
                "golem1",new Pack("island",3,8),"golem2",new Pack("island",3,8),"golem3",new Pack("island",3,8),
                "ice_queen",new Pack("island",5,8),"aetherling",new Pack("island",8,10),
                "vampire_countess",new Pack("graveyard",5,10),"rimefang",new Pack("graveyard",1,3),
                "crystal_serpent",new Pack("graveyard",8,12),"crystal_crocodile",new Pack("graveyard",8,12)));
        for (String species : List.of("cloudhart","vesper_owl","spire_drake","tideclaw","aurora_ray"))
            packs.put(species,new Pack("island",4,8));
        for (String species : List.of("sun_scarab","opal_cobra","sirocco","glass_stinger","maw_of_dust"))
            packs.put(species,new Pack("desert",4,8));
        packs.put("veyl",new Pack("ruins2",1,3));
        packs.put("kharoz",new Pack("desert",1,3));
        packs.put("ossivar",new Pack("wetlands",1,3));
        packs.put("vorrakh",new Pack("sobioor",1,3));
        packs.put("khepra",new Pack("sobioor",8,13));
        packs.put("siltmaw",new Pack("sobioor",8,13));
        packs.put("cindermaw",new Pack("sobioor",4,7));
        packs.put("slagback",new Pack("sobioor",6,10));
        packs.put("pyre_herald",new Pack("sobioor",4,7));
        packs.put("mire_harrower",new Pack("wetlands",20,30));
        packs.put("bilewraith",new Pack("wetlands",20,30));
        packs.put("vesperion",new Pack("graveyard",1,3));
        packs.put("giltwatch",new Pack("ruins2",6,12));
        packs.put("gloomfang",new Pack("ruins2",20,30));
        packs.put("road_breaker",new Pack("ruins2",4,6));
        packs.put("road_bowyer",new Pack("ruins2",4,6));
        packs.put("road_hexer",new Pack("ruins2",4,6));
        packs.put("road_knife",new Pack("ruins2",4,6));
        packs.put("road_warden",new Pack("ruins2",4,6));
        packs.put("knellwing",new Pack("graveyard",15,24));
        packs.put("cinder_eye",new Pack("wetlands",20,30));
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
                if(pack.region.equals("desert")) check(key.equals("dune_reaver") ? point.y()>58000 : Math.max(Math.abs(point.x()), Math.abs(point.y()))>=63000,"Inside Bazaar: "+key);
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
            for(var mob:before) if(region.getKey().equals("island") || packs.containsKey(mob.species())) check(population.died(mob.id(),1),"Death");
            boolean desert=region.getKey().equals("desert");
            if(desert || region.getKey().equals("island")) {
                int expected=desert?41:45;
                check(before.size()==expected && population.snapshot().isEmpty(),"Population clearance");
                var original=new HashSet<Integer>();
                for(var m:before) original.add(m.id());
                var replacements=new HashSet<Integer>();
                int total=0;
                for(int[] wave:desert ? new int[][]{{14,20},{15,20},{90,1}} : new int[][]{{10,8},{14,20},{15,14},{60,3}}) {
                    int due=wave[0]*GameLoop.TICKS_PER_SECOND+1;
                    population.advance(due-1,List.of());
                    check(population.snapshot().size()==total,"Early " + region.getKey() + " respawn "+due);
                    population.advance(due,List.of());
                    total+=wave[1];
                    check(population.snapshot().size()==total,"Late " + region.getKey() + " respawn "+due);
                    for(var m:population.snapshot()) {
                        if(!replacements.add(m.id())) continue; // Older waves can already be wandering.
                        check(!original.contains(m.id()),"Reused " + region.getKey() + " ID");
                        if(!sites.has(m.species())) continue;
                        boolean valid=false;
                        for(var raw:sites.getAsJsonArray(m.species())) {
                            var pair=raw.getAsJsonArray();
                            if(m.position().x()==Math.round(1000*pair.get(0).getAsDouble()) &&
                               m.position().y()==Math.round(1000*pair.get(1).getAsDouble())) valid=true;
                        }
                        check(valid,"Wrong " + region.getKey() + " spawn "+m);
                    }
                }
                check(replacements.size()==expected,"Stale " + region.getKey() + " IDs");
            } else if(region.getKey().equals("wetlands")) {
                check(population.snapshot().isEmpty(),"Wetlands monsters still active after death");
                population.advance(1500,List.of());
                check(population.snapshot().isEmpty(),"Early Wetlands respawn");
                population.advance(1501,List.of());
                var fresh=population.snapshot();
                var ids=new HashSet<Integer>();
                for(var m:fresh) {
                    check(ids.add(m.id()) && before.stream().noneMatch(old->old.id()==m.id()),"Reused monster ID");
                    boolean allowed=false;
                    for(var raw:sites.getAsJsonArray(m.species())) {
                        var pair=raw.getAsJsonArray();
                        if(m.position().x()==1000*pair.get(0).getAsDouble()
                                && m.position().y()==1000*pair.get(1).getAsDouble()) allowed=true;
                    }
                    check(allowed,"Respawn outside territory "+m);
                }
                for(String key:List.of("mire_harrower","cinder_eye","bilewraith"))
                    check(fresh.stream().filter(m->m.species().equals(key)).count()==20,"Respawn count "+key);
                check(fresh.size()==60,"Early Ossivar");
                population.advance(9001,List.of());
                check(population.snapshot().stream().filter(m->m.species().equals("ossivar")).count()==1,"Ossivar respawn");
            } else if(region.getKey().equals("ruins2")) {
                population.advance(1800,List.of());
                check(population.snapshot().isEmpty(),"Highwaymen respawned early");
                population.advance(1801,List.of());
                var fresh=population.snapshot();
                check(fresh.size()==46,"Early Collector");
                population.advance(9000,List.of());
                check(population.snapshot().size()==46,"Early Collector");
                population.advance(9001,List.of());
                check(population.snapshot().stream().filter(m->m.species().equals("veyl")).count()==1,"Collector respawn");
                check(fresh.stream().noneMatch(m->before.stream().anyMatch(old->old.id()==m.id())),"Stale highwayman");
                for(var role:packs.keySet()) if(role.startsWith("road_"))
                    check(fresh.stream().filter(m->m.species().equals(role)).count()==4,"Missing "+role);
            } else population.advance(9001,List.of());
            var after=population.snapshot();
            check(after.size()==before.size(),"Respawn count "+region.getKey());
            var occupied=new HashSet<Point>();
            for(var m:after) check(occupied.add(m.position()),"Respawn collision");
        }
        System.out.println("Regional pack counts, site routes and simultaneous respawns passed");
    }
    static void bossPursuit(NavigationMap map) throws Exception {
        var config=com.google.gson.JsonParser.parseString(Files.readString(Path.of("monsters.json"))).getAsJsonObject();
        var groups=new com.google.gson.Gson().fromJson(config.get("ruins2"),MonsterPopulation.Group[].class);
        var boss=Arrays.stream(groups).filter(g->g.species().equals("veyl")).findFirst().orElseThrow();
        var pop=new MonsterPopulation(map,new MonsterPopulation.Group[]{boss},new Random(7));
        Point home=pop.snapshot().getFirst().position();
        var far=map.point(map.nearest(new Point(home.x()-19000,home.y(),home.height()),2000,6000));
        for(int t=1;t<=60;t++) pop.advance(t,List.of(player(7,"ruins2",far)));
        check(pop.snapshot().getFirst().target()==0,"Leash must not enlarge aggro");
        for(int t=61;t<=120;t++) pop.advance(t,List.of(player(7,"ruins2",home)));
        for(int t=121;t<=500;t++) pop.advance(t,List.of(player(7,"ruins2",far)));
        var pursuit=pop.snapshot().getFirst();
        check(pursuit.target()==7 && pursuit.position().horizontal().distanceSquared(home.horizontal())>4000L*4000,
                "Boss failed to pursue at 19m "+pursuit);
        for(int t=501;t<=570;t++) pop.advance(t,List.of(player(7,"ruins2",map.spawn())));
        check(pop.snapshot().getFirst().target()==0,"Boss did not break pursuit");
    }

    static void bazaarPursuit(NavigationMap map) throws Exception {
        var config=com.google.gson.JsonParser.parseString(Files.readString(Path.of("monsters.json"))).getAsJsonObject();
        var groups=new com.google.gson.Gson().fromJson(config.get("desert"),MonsterPopulation.Group[].class);
        var finder=new MovementPathfinder(map);
        var routes=new HashMap<Point,List<Point>>();
        for(int seed=0;seed<40 && routes.size()<73;seed++) {
            var pop=new MonsterPopulation(map,groups,new Random(seed));
            var paths=new ArrayList<List<Point>>();
            for(var mob:pop.snapshot()) {
                var path=routes.computeIfAbsent(mob.position(),p->finder.findPath(map.surface(p,0),
                        map.nearest(map.spawn(),750,500),map.size()*4));
                check(!path.isEmpty(),"No Bazaar route "+mob);
                paths.add(path);
                pop.retaliate(mob.id(),paths.size());
            }
            int end=paths.stream().mapToInt(List::size).max().orElseThrow()*20+150;
            var team=new ArrayList<World.Snapshot>();
            for(int t=0;t<=end;t++) {
                if(t%20==0) {
                    team.clear();
                    for(var path:paths) team.add(player(team.size()+1,"desert",path.get(Math.min(path.size()-1,t/20))));
                }
                pop.advance(t,team);
                if(t%10!=0) continue;
                for(var mob:pop.snapshot()) {
                    var p=mob.position();
                    check(Math.abs(p.x())>52250 || p.y()<-52250 || p.y()>55250,"Bazaar breach "+mob);
                    if(t==30) check(mob.target()!=0,"No pursuit "+mob);
                    if(t==end) check(mob.target()==0,"Kept Bazaar target "+mob);
                }
            }
        }
        check(routes.size()==73,"Bazaar spawn coverage "+routes.size());
        System.out.println("Bazaar pursuit passed from all 73 sites");
    }

    static void roadPursuit(NavigationMap map) throws Exception {
        var pathfinder=new MovementPathfinder(map);
        var config=com.google.gson.JsonParser.parseString(Files.readString(Path.of("monsters.json"))).getAsJsonObject();
        var groups=new com.google.gson.Gson().fromJson(config.get("ruins2"),MonsterPopulation.Group[].class);
        groups=java.util.Arrays.stream(groups).filter(g->g.species().startsWith("road_")).toArray(MonsterPopulation.Group[]::new);
        var gates=new HashSet<String>();
        var starts=new HashSet<Point>();
        for(int seed=0;seed<12 && starts.size()<30;seed++) {
            var pop=new MonsterPopulation(map,groups,new Random(seed));
            var team=new ArrayList<World.Snapshot>();
            var paths=new ArrayList<List<Point>>();
            var home=pop.snapshot();
            for(var mob:home) {
                var p=mob.position();
                starts.add(p);
                var path=pathfinder.findPath(map.surface(p,0),map.nearest(map.spawn(),750,500),map.size()*4);
                check(!path.isEmpty(),"No return path "+p);
                paths.add(path);
                for(var q:path) {
                    if(Math.abs(q.x()-4000)<4000 && Math.abs(q.y()-26500)<1000) gates.add("south");
                    if(Math.abs(q.x()-4000)<4000 && Math.abs(q.y()+77000)<1000) gates.add("north");
                    if(Math.abs(q.x()-75000)<1000 && Math.abs(q.y()+20000)<4000) gates.add("east");
                    if(Math.abs(q.x()+65000)<1000 && Math.abs(q.y()+27500)<5000) gates.add("west");
                }
            }
            int length=paths.stream().mapToInt(List::size).max().orElseThrow();
            for(int t=0;t<=length*15+150;t+=15){
                team.clear();
                for(var path:paths)team.add(player(team.size()+1,"ruins2",path.get(Math.min(path.size()-1,1+Math.max(0,t-60)/15))));
                for(int j=0;j<15;j++) pop.advance(t+j,team);
                var live=pop.snapshot();
                for(int i=0;i<live.size();i++){
                    var m=live.get(i);
                    var p=m.position();
                    if(t==45)check(m.target()!=0,"No aggro "+m);
                    check(p.horizontal().distanceSquared(home.get(i).position().horizontal())<=14000L*14000,"Leash "+m);
                    check(p.x()<-73000 || p.x()>81000 || p.y()<-84000 || p.y()>34000,"Town breach "+m);
                    if(t>length*15+90) check(m.target()==0,"Kept town target");
                }
            }
        }
        check(starts.size()==30 && gates.size()==4,"Coverage "+starts.size()+" "+gates);
        System.out.println("Road pursuit passed: "+starts.size()+" starts, "+gates);
    }
    public static void main(String[] args) throws Exception {
        var maps=new HashMap<String,NavigationMap>();
        for(var region:Regions.ALL) maps.put(region,NavigationMap.load(Path.of("maps",region+".nav")));
        var all=MonsterPopulation.load(new World(maps));
        var city=all.get("ruins2");
        var dens=city.snapshot().stream().filter(m->m.species().equals("gloomfang")).toList();
        check(dens.size()==20,"Missing Gloomfangs");
        for(int i=0;i<20;i+=4) {
            var prey=player(101,"ruins2",dens.get(i).position());
            for(int t=1;t<=90;t++) city.advance(i*100L+t,List.of(prey));
            check(city.snapshot().stream().filter(m->m.species().equals("gloomfang") && m.target()==101).count()==4,
                    "Expected just one den to hunt at "+prey.position());
        }
        bossPursuit(maps.get("ruins2"));
        bazaarPursuit(maps.get("desert"));
        roadPursuit(maps.get("ruins2"));
        checkPools(maps,new World(maps));
        check(all.size()==Regions.ALL.size()-1,"Missing populations");
        for(var entry:all.entrySet()) {
            var population=entry.getValue();
            var initial=population.snapshot();
            int expected=switch(entry.getKey()) { case "pines" -> 3; case "sobioor" -> 31; case "island" -> 45; case "wetlands" -> 61; case "ruins2" -> 47; case "graveyard" -> 38; case "desert" -> 41; default -> 0; };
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
