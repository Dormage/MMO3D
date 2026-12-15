package com.example.mmo.game;

import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import java.nio.file.*;
import java.util.*;

public final class TravelTest {
    private final Map<String,NavigationMap> maps = new HashMap<>();
    private final World world;
    private final Path file;
    private final PlayerStore store;
    private final long account;
    private final int id;
    private long tick;

    private TravelTest(Path file) throws Exception {
        this.file = file;
        for (String name : Regions.ALL) maps.put(name,NavigationMap.load(Path.of("maps",name+".nav")));
        world = new World(maps);
        store = new PlayerStore(file);
        account = store.authenticate("Voyager","sample",true);
        id = store.list(account).getFirst().id();
        check(world.spawn(id,"town")==World.Result.SPAWNED,"Town spawn");
    }

    private static void check(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    private void approach(String region) {
        var map = maps.get(region);
        var portal = map.services().get(108);
        check(portal != null,"Missing portal in "+region);
        int target = map.surface(world.approach(region),0);
        check(map.portal().position().equals(map.services().get(108)),"Gate moved in "+region);
        check(target >= 0,"No portal approach in "+region);
        check(world.move(id,map.point(target).horizontal(),++tick)==World.Result.ACCEPTED,
                "No walk from arrival to gate in "+region+" at "+world.snapshot(id));
        for (int i=0; i<1500 && world.snapshot(id).moving(); i++) world.advance(id,++tick);
        check(world.nearService(id,108),"Gate out of range in "+region);
    }

    private boolean travel(String origin,String destination) throws Exception {
        return world.teleport(id,origin,destination,(from,to,spawn)->store.travel(id,from,to,spawn));
    }

    private void arrive(String origin,String destination) throws Exception {
        check(travel(origin,destination),"Failed travel "+origin+" -> "+destination);
        var saved = new PlayerStore(file).list(account).getFirst();
        var map = maps.get(destination);
        var expected = map.point(map.nearest(map.spawn(),750,500));
        check(saved.region().equals(destination) && saved.location().start().equals(expected)
                && saved.location().end().equals(expected) && saved.location().progress()==0,"Wrong DB destination");
        check(!world.snapshot(id).moving() && world.snapshot(id).position().equals(expected),"Wrong arrival");
        world.despawn(id);
        check(world.restore(id,saved.region(),saved.location())==World.Result.SPAWNED,"Login failed");
        check(world.snapshot(id).position().equals(expected),"Wrong location after reconnect");
    }

    private void run() throws Exception {
        check(!travel("town","island"),"Out of range");
        for (String destination : Regions.ALL) {
            if (destination.equals("town")) continue;
            approach("town");
            check(!travel("town","town") && !travel("wetlands","town") && !travel("town","unknown"),"Invalid route accepted");
            var before = world.snapshot(id);
            try {
                world.teleport(id,"town",destination,(from,to,p)->store.travel(id,"wrong",to,p));
                throw new AssertionError("Wrong saved origin accepted");
            } catch (java.sql.SQLException expected) {
                check(before.equals(world.snapshot(id)),"Failed save moved player");
            }
            arrive("town",destination);
            approach(destination);
            check(!travel(destination,destination.equals("island") ? "desert" : "island"),"Bypassed hub");
            arrive(destination,"town");
            System.out.println("Round trip and reconnect passed: "+destination);
        }
    }

    public static void main(String[] args) throws Exception {
        var path = Files.createTempDirectory(Path.of("build"),"travel-").resolve("db.sqlite");
        try { new TravelTest(path).run(); }
        finally { Files.deleteIfExists(path); Files.delete(path.getParent()); }
    }
}
