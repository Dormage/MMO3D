package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import com.google.gson.JsonParser;
import java.nio.file.*;
import java.util.*;

/** Seed only a disposable server directory for test_online_wildlife.gd. */
public final class WildlifeFixture {
    private static void success(String error) {
        if (error != null && !error.isEmpty()) throw new IllegalStateException(error);
    }

    @SuppressWarnings("unchecked")
    public static void main(String[] args) throws Exception {
        Path dir = Path.of(args[0]);
        Files.createDirectory(dir.resolve("data"));
        var map = NavigationMap.load(Path.of("maps/town.nav"));
        var world = new World(Map.of("town",map));
        var population = MonsterPopulation.load(world, Files.createDirectory(dir.resolve("world-edits"))).get("town");
        var layout = population.editorLayout();
        var settings = (Map<String,MonsterPopulation.Settings>)layout.get("settings");
        var sites = new HashMap<String,double[][]>();
        var animals = List.of("bee","bear","bear_cub","piglet","mole","elephant_calf","mama_elephant","papa_elephant","duck","lamb","deer","peacock","wolf");
        // Find an open patch large enough for the full starter roster.
        List<NavigationMap.Point> grid = new ArrayList<>();
        search: for(int y=-30250;y>-100000;y-=500) {
            for(int x=-4750;x<10000;x+=500) {
                grid.clear();
                for(int n=0;n<animals.size();n++) {
                    int column=(n/4)%2==0?n%4:3-n%4;
                    int cell=map.uniqueSurface(new NavigationMap.Point(x+column*3000,y-n/4*3000,0).horizontal());
                    if(cell<0 || !population.permitsSpawn(map.point(cell))) break;
                    grid.add(map.point(cell));
                }
                if(grid.size()==animals.size()) break search;
            }
        }
        if(grid.size()!=animals.size()) throw new IllegalStateException("No wildlife test area");
        int i=0;
        for(var key:animals) {
            settings.put(key,new MonsterPopulation.Settings(1,0,0,3));
            var site=grid.get(i++);
            sites.put(key,new double[][]{{site.x()/1000.,site.y()/1000.}});
        }
        population.saveLayout(new MonsterPopulation.Layout((String)layout.get("revision"),sites,Map.of(),settings));
        var store = new PlayerStore(dir.resolve("data/mmo3d.sqlite"));
        var p = grid.getFirst();
        var loc = new MovementState.Location(p,p,0);
        for (String name : List.of("WildTesterA","WildTesterB")) {
            int id = store.list(store.authenticate(name,"wildlifeFixture",true)).getFirst().id();
            world.restore(id,"town",loc);
            store.save(Map.of(id,loc));
            var bag = new InventoryService(id,world,store,QuestCatalog.load(Path.of("../data/quests.json")), event -> {});
            var q = bag.quests();
            success(q.complete("joining_the_world",105));
            success(q.accept("bee_venom",1009));
            success(q.accept("bottled_thunder",1014));
            success(q.accept("crag_pass",1008));
            bag.gather("ore",3,p);
            q.progress(QuestService.Cause.GATHER,"ore",1,3);
            var rev = JsonParser.parseString(bag.snapshot("")).getAsJsonObject().getAsJsonObject("state").get("rev");
            success(bag.request("{\"action\":\"pickup_nearby\",\"rev\":"+rev+"}"));
            success(q.complete("bottled_thunder",1014));
        }
    }
}
