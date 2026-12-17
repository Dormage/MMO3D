package com.example.mmo.game.navigation;

import java.io.*;
import java.nio.file.*;
import java.nio.file.attribute.FileTime;
import java.util.List;

public final class CacheTest {
    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Cache or layer invariant failed");
    }

    // Two floors over one cell. The lower L has no edge across its missing corner.
    private static void write(Path path, String id, int upper) throws IOException {
        write(path,id,upper,750);
    }

    private static void write(Path path, String id, int upper, int gateX) throws IOException {
        try (var out=new DataOutputStream(Files.newOutputStream(path))) {
            out.writeInt(0x4e415631);
            out.writeInt(id.length());
            out.writeBytes(id);
            out.writeInt(500);
            for (int v:new int[]{250,250,0,1,108,gateX,250,0,4}) out.writeInt(v);
            int[][] data={
                {0,0,0,1,-1,-1,-1},
                {1,0,0,-1,0,2,-1},
                {1,1,100,-1,-1,-1,1},
                {0,0,upper,-1,-1,-1,-1}
            };
            for (int[] row:data) for (int v:row) out.writeInt(v);
            out.writeInt(0);
        }
        Files.writeString(path.resolveSibling(id+".sha256"),"fixture");
    }

    public static void main(String[] args) throws IOException {
        Path tmp=Files.createTempDirectory(Path.of("build"),"navigation-test-");
        Path stage=Files.createDirectory(tmp.resolve("stage"));
        Path cache=Files.createDirectory(tmp.resolve("cache"));
        Path town=cache.resolve("town.nav"), wetlands=cache.resolve("wetlands.nav");
        try {
            for (String id:NavigationBootstrap.REGIONS) write(stage.resolve(id+".nav"),id,3000);
            var map=NavigationBootstrap.publish(stage,cache).get("town");
            check(map.surface(map.spawn(),0)==0);
            // Forced movement must stop at the edge, without routing around the corner.
            var world=new com.example.mmo.game.World(java.util.Map.of("town",map));
            world.spawn(1,"town");
            world.push(1,new NavigationMap.Point(-750,250,0),1);
            for(int tick=2;tick<=40;tick++) world.advance(1,tick);
            check(world.anchor(1).equals(map.point(1)));
            check(map.surface(new NavigationMap.Point(250,250,3000),0)==3);
            check(map.surface(map.spawn(),3000)==-1);
            check(!map.canStep(0,2) && !map.canStep(0,3));
            var finder=new MovementPathfinder(map);
            check(finder.findPath(0,2,10).size()==3);
            check(finder.findPath(0,3,10).isEmpty());

            var old=FileTime.fromMillis(1000000000L);
            Files.setLastModifiedTime(town,old);
            Files.setLastModifiedTime(wetlands,old);
            for (String id:NavigationBootstrap.REGIONS) write(stage.resolve(id+".nav"),id,3000);
            write(stage.resolve("wetlands.nav"),"wetlands",4000);
            NavigationBootstrap.publish(stage,cache);
            check(Files.getLastModifiedTime(town).equals(old));
            check(NavigationMap.load(wetlands).point(3).height()==4000);

            // Only the invalid region should need a staged export.
            var hits=new java.util.HashMap<String,NavigationMap>();
            for (String id:NavigationBootstrap.REGIONS) {
                Path nav=cache.resolve(id+".nav");
                Files.writeString(cache.resolve(id+".sha256"),NavigationBootstrap.stamp("source",nav));
                var hit=NavigationBootstrap.cached(cache,id,"source");
                check(hit!=null);
                hits.put(id,hit);
                Files.deleteIfExists(stage.resolve(id+".nav"));
                Files.deleteIfExists(stage.resolve(id+".sha256"));
            }
            check(NavigationBootstrap.cached(cache,"town","different")==null);
            var stamp=cache.resolve("wetlands.sha256");
            var good=Files.readString(stamp);
            Files.writeString(stamp,"source");
            check(NavigationBootstrap.cached(cache,"wetlands","source")==null);
            Files.writeString(stamp,good);
            Files.delete(wetlands);
            check(NavigationBootstrap.cached(cache,"wetlands","source")==null);
            // Structurally valid but different bytes, with the original timestamp.
            write(wetlands,"wetlands",3500);
            Files.writeString(stamp,good);
            Files.setLastModifiedTime(wetlands,old);
            check(NavigationBootstrap.cached(cache,"wetlands","source")==null);
            hits.remove("wetlands");
            write(stage.resolve("wetlands.nav"),"wetlands",4000);
            Files.writeString(stage.resolve("wetlands.sha256"),good);
            var mixed=NavigationBootstrap.publish(stage,cache,hits);
            check(mixed.get("town")==hits.get("town") && Files.getLastModifiedTime(town).equals(old));
            check(NavigationBootstrap.cached(cache,"wetlands","source").point(3).height()==4000);

            for (String id:NavigationBootstrap.REGIONS) write(stage.resolve(id+".nav"),id,5000);
            write(stage.resolve("wetlands.nav"),"wetlands",5000,10000);
            try {
                NavigationBootstrap.publish(stage,cache);
                throw new AssertionError("Unreachable gate accepted");
            } catch (IOException expected) {
                check(NavigationMap.load(town).point(3).height()==3000);
                check(NavigationMap.load(wetlands).point(3).height()==4000);
            }
            write(stage.resolve("wetlands.nav"),"wetlands",5000);
            Files.write(stage.resolve("wetlands.nav"),new byte[]{0});
            try {
                NavigationBootstrap.publish(stage,cache);
                throw new AssertionError("Incomplete export accepted");
            } catch (IOException expected) {
                check(NavigationMap.load(town).point(3).height()==3000);
                check(NavigationMap.load(wetlands).point(3).height()==4000);
            }
            System.out.println("Layer, corner, disconnect, cache refresh and failed export checks passed");
        } finally {
            for (Path dir:List.of(stage,cache)) {
                for (String id:NavigationBootstrap.REGIONS) {
                    Files.deleteIfExists(dir.resolve(id+".nav"));
                    Files.deleteIfExists(dir.resolve(id+".sha256"));
                }
                Files.delete(dir);
            }
            Files.delete(tmp);
        }
    }
}
