package com.example.mmo.game.navigation;

import com.example.mmo.game.NpcLayout;
import com.google.gson.JsonParser;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import com.example.mmo.game.navigation.NavigationMap.Point;

public final class NavigationTest {
    private final NavigationMap map;
    private final MovementPathfinder finder;
    private final int spawn;
    private final List<String> routes = new ArrayList<>();

    private NavigationTest(Path path, String region) throws IOException {
        map=NavigationMap.load(path);
        check(map.region().equals(region),"Wrong region");
        finder=new MovementPathfinder(map);
        spawn=map.nearest(map.spawn(),750,500);
        check(map.surface(new Point(Integer.MIN_VALUE,0,0),500)==-1,"Outside bounds");
        check(map.surface(new Point(0,0,99999),500)==-1,"Wrong height");
        check(finder.findPath(spawn,-1,1000).isEmpty(),"Invalid target");
    }

    private static void check(boolean valid,String message) {
        if (!valid) throw new AssertionError(message);
    }

    private List<Point> route(String name,int from,int to) {
        List<Point> path=finder.findPath(from,to,100_000);
        check(path.size()>1,"No route "+name+" "+from+" -> "+to);
        check(path.equals(finder.findPath(from,to,100_000)),"Non-repeatable "+name);
        check(finder.findPath(from,to,1).isEmpty(),"Search budget");
        int prev=from;
        var line=new StringBuilder(name);
        for (int i=0; i<path.size(); i++) {
            Point p=path.get(i);
            int id=map.surface(p,0);
            check(i==0 ? id==from : map.canStep(prev,id),"Illegal edge "+name);
            prev=id;
            line.append(" ").append(p.x()).append(",").append(p.height()).append(",").append(p.y());
        }
        check(prev==to,"Partial route "+name);
        routes.add(line.toString());
        System.out.println(name+" "+path.size()+" samples");
        return path;
    }

    private void both(String name,int a,int b) {
        route(name,a,b);
        route(name+"-back",b,a);
    }

    private void street(String name, int x, int z, int endX, int endZ) {
        int from=map.clickSurface(new Point(x,z,0).horizontal());
        int to=map.clickSurface(new Point(endX,endZ,0).horizontal());
        check(from>=0 && to>=0,"Blocked street endpoint "+name);
        int samples=1+(Math.abs(x-endX)+Math.abs(z-endZ))/map.cellMillimetres();
        for (String direction : List.of(name,name+"-back")) {
            var path=route(direction,from,to);
            check(path.size()==samples,"Detour on "+direction);
            for (var p:path)
                check(x==endX ? Math.abs(p.x()-x)<=500 : Math.abs(p.y()-z)<=500,"Left lane "+direction);
            int swap=from; from=to; to=swap;
        }
    }

    private void residents() throws IOException {
        // Check the actual client destinations, including quest givers and
        // villagers without service colliders. Don't read local editor saves.
        var empty=Files.createTempDirectory(Path.of("build"),"town-defaults-");
        NpcLayout defaults;
        try { defaults=new NpcLayout(map,empty); }
        finally { Files.delete(empty); }
        var actors=JsonParser.parseString(defaults.packet()).getAsJsonObject().getAsJsonArray("actors");
        for (var entry:actors) {
            var actor=entry.getAsJsonObject();
            int id=actor.get("id").getAsInt();
            var spot=defaults.actor(id);
            var approach=actor.getAsJsonArray("approach");
            var goal=new Point(approach.get(0).getAsInt(),approach.get(2).getAsInt(),approach.get(1).getAsInt());
            int cell=map.surface(goal,0);
            check(cell>=0 && goal.horizontal().distanceSquared(spot.horizontal())<=2450L*2450,
                    "Out of interaction range "+id);
            check(!finder.findPath(spawn,cell,100_000).isEmpty(),"Unreachable NPC "+id);
            if (map.region().equals("town") && id>=1000 && Math.max(Math.abs(spot.x()),Math.abs(spot.y()))<50000)
                check(map.surface(spot,100)>=0,"Resident inside a building "+id);
        }
        System.out.println(map.region()+" interaction points checked: "+actors.size());
    }

    private void town() throws IOException {
        var ground=map.walkableSurfaces();
        for (var axis:List.<java.util.function.ToIntFunction<Point>>of(Point::x,Point::y)) {
            var bounds=ground.stream().mapToInt(axis).summaryStatistics();
            int span=bounds.getMax()-bounds.getMin()+map.cellMillimetres();
            check(Math.abs(span-250000)<=2000,"Unexpected First City span in mm "+span);
        }
        check(map.services().size()==18,"Missing furniture");
        both("north",spawn,map.nearest(new Point(250,-25750,0),750,350));
        both("south",spawn,map.nearest(new Point(250,31750,0),750,350));
        both("east",spawn,map.nearest(new Point(31250,750,0),750,350));
        both("west",spawn,map.nearest(new Point(-29750,-250,0),750,350));
        // A route to either meadow can detour through the opposite gate.
        // Test the actual click lane in both directions at the west-gate report's offset.
        for (int side : new int[]{-1,1}) {
            String gate = side<0 ? "west-gate" : "east-gate";
            int inside = map.uniqueSurface(new Point(side*47750,-750,0).horizontal());
            int outside = map.clickSurface(new Point(side*56250,-750,0).horizontal());
            check(route(gate,inside,outside).size()<=20,"Detour leaving "+gate);
            check(route(gate+"-back",outside,inside).size()<=20,"Detour entering "+gate);
        }
        both("east-meadow",spawn,map.nearest(new Point(85000,0,-1200),750,500));
        both("west-meadow",spawn,map.nearest(new Point(-85000,0,1000),750,500));
        street("west-farm-lane",-10250,12250,-10250,25750);
        street("mill-road",-250,14250,-250,31750);
        street("east-farm-lane",10250,13250,10250,27750);
        street("north-alley",14250,-19250,14250,-6250);
        street("crop-beds",-13750,26750,18750,26750);
        street("cattle-pen",2250,-23750,2250,-12750);
        street("sheep-pen",21750,5750,27750,5750);
        for (var p:List.of(new Point(-15250,18750,0),new Point(19250,-11750,0),
                new Point(-7750,2250,0),new Point(29250,3750,0)))
            check(map.clickSurface(p.horizontal())<0,"Walkable house, well or stall "+p);
        residents();
        map.services().forEach((id,p)->{
            check(map.surface(p,300)==-1,"Service is walkable "+id);
            int target=map.nearest(p,2300,400);
            both("service-"+id,spawn,target);
        });
    }

    private void wetlands() {
        // Surveyed bank endpoints and mid-deck heights in millimetres.
        int[][] spans={
            {-81281,-45025,922,-64229,-52955,585,1270},
            {-30350,13486,900,-13070,-36,1518,1490},
            {-21301,-34105,324,-16069,-20415,1474,1110},
            {13981,13051,897,42000,12339,901,1930}
        };
        for (int i=0; i<spans.length; i++) {
            int[] s=spans[i];
            int a=map.nearest(new Point(s[0],s[1],s[2]),700,400);
            int b=map.nearest(new Point(s[3],s[4],s[5]),700,400);
            both("bank-"+i,spawn,i==3 ? b : a);
            for (int d=0; d<2; d++) {
                var path=route("bridge-"+i+"-"+d,d==0?a:b,d==0?b:a);
                check(path.stream().anyMatch(p->Math.hypot(p.x()-(s[0]+s[3])/2,p.y()-(s[1]+s[4])/2)<1500
                        && Math.abs(p.height()-s[6])<350),"Missed deck "+i);
            }
        }
        both("sluice",spawn,map.nearest(new Point(72000,10000,1338),700,400));
        both("rib-court",spawn,map.nearest(new Point(81000,-57000,2488),700,400));
        both("eye-flower",spawn,map.nearest(new Point(-11000,-5000,1869),700,400));
    }

    private void secondCity() throws IOException {
        residents();
        for (var entry:Map.of("north",new Point(3750,-87750,0),
                "west",new Point(-75750,-28250,0),"east",new Point(83750,-19750,0),
                "south",new Point(3750,36250,0),"summit",new Point(-61250,-80250,0)).entrySet()) {
            both(entry.getKey(),spawn,map.clickSurface(entry.getValue().horizontal()));
        }
    }

    public static void main(String[] args) throws IOException {
        for (String region:List.of("town","wetlands","ruins2")) {
            var test=new NavigationTest(Path.of(args[0],region+".nav"),region);
            switch (region) {
                case "town" -> test.town();
                case "ruins2" -> test.secondCity();
                default -> test.wetlands();
            }
            Files.write(Path.of("build",region+".routes"),test.routes);
            System.out.printf("%s OK: %d surfaces, %d routes%n",region,test.map.size(),test.routes.size());
        }
    }
}
