package com.example.mmo.game.navigation;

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

    private void town() {
        check(map.services().size()==18,"Missing furniture");
        both("north",spawn,map.nearest(new Point(250,-25750,0),750,350));
        both("south",spawn,map.nearest(new Point(250,31750,0),750,350));
        both("east",spawn,map.nearest(new Point(31250,750,0),750,350));
        both("west",spawn,map.nearest(new Point(-29750,-250,0),750,350));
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

    public static void main(String[] args) throws IOException {
        for (String region:List.of("town","wetlands")) {
            var test=new NavigationTest(Path.of(args[0],region+".nav"),region);
            if (region.equals("town")) test.town(); else test.wetlands();
            Files.write(Path.of("build",region+".routes"),test.routes);
            System.out.printf("%s OK: %d surfaces, %d routes%n",region,test.map.size(),test.routes.size());
        }
    }
}
