package com.example.mmo.game;

import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.game.navigation.MovementPathfinder;
import java.nio.file.Files;
import com.example.mmo.game.navigation.NavigationMap.Point;
import java.nio.file.Path;
import java.util.*;

public final class MonsterTest {
    static void editorTest(NavigationMap map) throws Exception {
        var file=Files.createTempDirectory("editor-").resolve("sites.json");
        var source=Path.of("../data/monster_sites.json");
        Files.copy(source,file);
        try {
            var json=com.google.gson.JsonParser.parseString(Files.readString(Path.of("monsters.json")));
            var groups=new com.google.gson.Gson().fromJson(json.getAsJsonObject().get("wetlands"),MonsterPopulation.Group[].class);
            var pop=new MonsterPopulation(map,groups,new Random(42),file);
            var override=file.resolveSibling("wetlands.json");
            pop.enableEditor(override);
            @SuppressWarnings("unchecked")
            var settings=(Map<String,MonsterPopulation.Settings>)pop.editorLayout().get("settings");
            settings.put("cinder_eye",new MonsterPopulation.Settings(15,4,2,9));
            var points=new HashMap<String,double[][]>();
            for(var g:groups) points.put(g.species(),pop.spawnSites().stream().filter(p->p.species().equals(g.species()))
                    .map(p->new double[]{p.x(),p.z()}).toArray(double[][]::new));
            var revision=(String)pop.editorLayout().get("revision");
            var pins=points.get("ossivar");
            var first=pins[0];
            pins[0]=pins[1];
            try {
                pop.saveLayout(new MonsterPopulation.Layout(revision,points,Map.of(),settings));
                throw new AssertionError("Accepted duplicate site");
            } catch(IllegalArgumentException expected) { check(!Files.exists(override) && Files.mismatch(source,file)==-1,"Invalid edit wrote to disk"); }
            pins[1]=first;
            points.put("cinder_eye",Arrays.copyOf(points.get("cinder_eye"),29));
            var circles=Arrays.stream(pins).map(p->new double[]{p[0],p[1],3}).toArray(double[][]::new);
            var edit=new MonsterPopulation.Layout(revision,points,Map.of("ossivar",circles),settings);
            var live=pop.snapshot();
            pop.saveLayout(edit);
            check(pop.snapshot().equals(live),"Save relocated live monsters");
            try { pop.saveLayout(edit); throw new AssertionError("Accepted stale layout"); }
            catch(IllegalArgumentException expected) { check(expected.getMessage().contains("Reload"),"Wrong save error"); }
            var restored=new MonsterPopulation(map,groups,new Random(42),file);
            pop.advance(1,List.of());
            check(pop.snapshot().size()==56,"Live count not applied");
            restored.enableEditor(override);
            check(restored.snapshot().size()==56 && restored.editorLayout().get("settings").equals(settings),"Settings lost");
            var eye=restored.snapshot().stream().filter(m->m.species().equals("cinder_eye")).findFirst().orElseThrow();
            restored.died(eye.id(),1);
            restored.advance(9L*GameLoop.TICKS_PER_SECOND,List.of());
            check(restored.snapshot().size()==55,"Early custom respawn");
            restored.advance(9L*GameLoop.TICKS_PER_SECOND+1,List.of());
            check(restored.snapshot().size()==56,"Missed custom respawn");
            check(restored.spawnSites().size()==92 && restored.spawnSites().equals(pop.spawnSites()),"Saved sites did not reload");
            check(((Map<?,?>)restored.editorLayout().get("paint")).containsKey("ossivar"),"Paint lost");
            var unused=Arrays.copyOfRange(points.get("cinder_eye"),15,18);
            points.put("cinder_eye",Arrays.copyOf(points.get("cinder_eye"),15));
            restored.saveLayout(new MonsterPopulation.Layout((String)restored.editorLayout().get("revision"),points,Map.of(),settings));
            var full=new MonsterPopulation(map,groups,new Random(42),file);
            full.enableEditor(override);
            var victim=full.snapshot().stream().filter(m->m.species().equals("cinder_eye")).findFirst().orElseThrow();
            full.died(victim.id(),0);
            full.advance(9L*GameLoop.TICKS_PER_SECOND,List.of());
            check(full.snapshot().size()==56,"Full pool failed to respawn");

            // Load a native-only override, then reuse three vacant points for foreign species.
            var world=new World(Map.of("wetlands",map));
            var expanded=MonsterPopulation.load(world,file.getParent()).get("wetlands");
            var editor=expanded.editorLayout();
            @SuppressWarnings("unchecked")
            var all=(Map<String,MonsterPopulation.Settings>)editor.get("settings");
            check(all.size()>settings.size() && all.get("rimefang").count()==0 && expanded.snapshot().size()==56,
                    "Old layout changed when expanding catalog");
            check(!((List<?>)editor.get("nativeSpecies")).contains("rimefang"),"Foreign species marked native");
            int remaining=unused.length;
            for(var key:List.of("rimefang","golem2","black_dragon_brood_fire")) {
                points.put(key,new double[][]{unused[--remaining]});
                all.put(key,new MonsterPopulation.Settings(1,2,1,7));
            }
            expanded.saveLayout(new MonsterPopulation.Layout((String)editor.get("revision"),points,Map.of(),all));
            expanded.advance(1,List.of());
            var reload=MonsterPopulation.load(world,file.getParent()).get("wetlands");
            for(var pool:List.of(expanded,reload))
                for(var key:List.of("rimefang","golem2","black_dragon_brood_fire"))
                    check(pool.snapshot().stream().filter(m->m.species().equals(key)).count()==1,"Missing foreign "+key);
            // Same footprint, separate populations. No manual eyes remain.
            var bounds=new double[][]{{-400,-400},{400,-400},{400,400},{-400,400}};
            var zones=List.of(new SpawnArea(1,"cinder_eye",bounds,new int[]{0,1,2},1),
                              new SpawnArea(2,"cinder_eye",bounds,new int[]{3,4,5},2));
            all.put("cinder_eye",new MonsterPopulation.Settings(0,4,2,9));
            reload.saveLayout(new MonsterPopulation.Layout((String)reload.editorLayout().get("revision"),points,Map.of(),all,zones));
            reload.advance(1,List.of());
            var restarted=MonsterPopulation.load(world,file.getParent()).get("wetlands");
            for(var population:List.of(reload,restarted)) {
                check(((List<?>)population.editorLayout().get("areas")).size()==2,"Polygon reload");
                for(int wave=1;wave<=3;wave++) {
                    var eyes=population.snapshot().stream().filter(m->m.species().equals("cinder_eye")).toList();
                    check(eyes.size()==3,"Combined area count");
                    for(var zone:zones) {
                        long members=eyes.stream().filter(m->Arrays.stream(zone.indices()).anyMatch(i->{
                            var q=points.get("cinder_eye")[i];
                            return m.position().x()==Math.round(q[0]*1000) && m.position().y()==Math.round(q[1]*1000);
                        })).count();
                        check(members==zone.count(),"Polygon respawn escaped its pool");
                    }
                    long now=wave*1000L;
                    for(var eyeLife:eyes) population.died(eyeLife.id(),now);
                    population.advance(now+9L*GameLoop.TICKS_PER_SECOND,List.of());
                }
            }
        } finally { Files.deleteIfExists(file.resolveSibling("wetlands.json")); Files.deleteIfExists(file); Files.deleteIfExists(file.getParent()); }
    }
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
                var walkable=new HashSet<>(maps.get("wetlands").walkableSurfaces());
                var pins=population.spawnSites();
                check(pins.size()==93 && new HashSet<>(pins).size()==93,"Editor lost or duplicated spawn sites");
                for(var pin:pins) {
                    var point=new Point((int)Math.round(pin.x()*1000),(int)Math.round(pin.z()*1000),
                            (int)Math.round(pin.height()*1000));
                    check(walkable.contains(point),"Editor site outside walkable ground "+pin);
                }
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
        editorTest(maps.get("wetlands"));
        var all=MonsterPopulation.load(new World(maps));
        for (String id : List.of("ruins2","desert","graveyard","pines","sobioor")) {
            var regionMap=maps.get(id);
            var ground=regionMap.walkableSurfaces();
            for (var axis:List.<java.util.function.ToIntFunction<Point>>of(Point::x,Point::y)) {
                var bounds=ground.stream().mapToInt(axis).summaryStatistics();
                int span=bounds.getMax()-bounds.getMin()+regionMap.cellMillimetres();
                check(Math.abs(span-250000)<=(id.equals("sobioor") ? 4000 : 2000),"Unexpected "+id+" span in mm "+span);
            }
        }
        var pines=maps.get("pines");
        var trails=new MovementPathfinder(pines);
        int origin=pines.nearest(pines.spawn(),750,500);
        for (var point : List.of(new Point(-35000,-10750,875),new Point(-36250,15000,550),
                new Point(-9000,27750,1080),new Point(-84000,-22000,800),new Point(-84000,9000,800),
                new Point(-2500,88000,800),new Point(-83000,-70000,4000),new Point(86000,-64000,7000),
                new Point(30000,95000,2000),new Point(82000,71000,5000))) {
            int end=pines.nearest(point,750,500);
            check(end>=0 && !trails.findPath(origin,end,pines.size()*4).isEmpty(),
                    "Unreachable Pines landmark "+point);
        }
        var graveyard=maps.get("graveyard");
        var moorPaths=new MovementPathfinder(graveyard);
        int start=graveyard.nearest(graveyard.spawn(),750,500);
        for (var point : List.of(new Point(-110000,0,3000),new Point(104000,-8000,1350),
                new Point(121000,-8000,700),new Point(-85000,-113000,10400),new Point(29000,115000,50))) {
            int end=graveyard.nearest(point,1000,600);
            check(end>=0 && !moorPaths.findPath(start,end,graveyard.size()*4).isEmpty(),
                    "Unreachable Graveyard landmark "+point);
        }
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
            int expected=switch(entry.getKey()) { case "pines" -> 3; case "sobioor" -> 31; case "dragon_lair" -> 1; case "island" -> 45; case "wetlands" -> 61; case "ruins2" -> 47; case "graveyard" -> 38; case "desert" -> 41; default -> 0; };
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
