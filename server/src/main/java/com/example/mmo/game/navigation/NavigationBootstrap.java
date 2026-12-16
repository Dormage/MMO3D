package com.example.mmo.game.navigation;

import java.io.*;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.security.*;
import java.util.*;

import static java.nio.file.StandardCopyOption.*;

/** The only startup path. Validate every region before publishing. */
public final class NavigationBootstrap {
    static final List<String> REGIONS = com.example.mmo.game.Regions.ALL;
    private static final Path PROJECT = Path.of("..").toAbsolutePath().normalize();

    public static void main(String[] args) throws Exception {
        var maps = start(Path.of("maps"));
        System.out.println("Navigation ready: " + maps.keySet() + " (offline)");
    }

    public static Map<String,NavigationMap> start(Path cache) throws Exception {
        Files.createDirectories(cache);
        Files.createDirectories(Path.of("build"));
        try (var channel=FileChannel.open(Path.of("build/export.lock"),
                StandardOpenOption.CREATE, StandardOpenOption.WRITE);
             var lock=channel.tryLock()) {
            if (lock==null) throw new IOException("Navigation export already running");
            Path stage=Files.createTempDirectory(Path.of("build"),"export-");
            try {
                for (String id: REGIONS) {
                    String digest=sourceDigest(id);
                    Path stamp=cache.resolve(id+".sha256");
                    boolean changed=!Files.exists(stamp) || !Files.readString(stamp).strip().equals(digest);
                    export(id,stage,changed);
                    if (!sourceDigest(id).equals(digest)) throw new IOException(id+" changed during export");
                    Files.writeString(stage.resolve(id+".sha256"),digest+"\n");
                }
                return publish(stage,cache);
            } finally {
                for (String id: REGIONS) {
                    Files.deleteIfExists(stage.resolve(id+".nav"));
                    Files.deleteIfExists(stage.resolve(id+".sha256"));
                }
                Files.deleteIfExists(stage);
            }
        }
    }

    // Hash source bytes as well as comparing output. A same-size GLB replacement
    // can otherwise be missed by the game's timestamp-based intermediate caches.
    private static String sourceDigest(String id) throws Exception {
        var files=new ArrayList<>(List.of("scenes/region_"+id+".tscn", "scripts/region_map.gd",
                "scripts/game_controller.gd","scripts/nav_world.gd","scripts/glb_util.gd",
                "scripts/town_services.gd","scripts/town_furniture.gd","player.tscn"));
        files.addAll(List.of("tools/export_navigation.gd","scripts/player_controller.gd",
                "scripts/town_terrain_collision.gd","scripts/deck_box_index.gd","data/regions.json"));
        var scene = Files.readString(PROJECT.resolve(files.getFirst()));
        var assets = java.util.regex.Pattern.compile("res://([^\"]+\\.glb)").matcher(scene);
        while (assets.find()) files.add(assets.group(1));
        if (!id.equals("town")) files.add("scripts/island_ground_cover.gd");
        switch (id) {
            case "wetlands" -> files.addAll(List.of("scripts/wetland_landscape.gd","scripts/wetland_spans.gd","assets/worlds/wetlands/marsh.png"));
            case "pines" -> files.addAll(List.of("scripts/island_landscape.gd","scripts/island_crossings.gd","scripts/island_sanctums.gd","scripts/island_rim.gd","assets/worlds/island/meadow.png"));
            case "island" -> files.add("scripts/sky_gardens.gd");
            case "graveyard" -> files.addAll(List.of("scripts/graveyard.gd","assets/worlds/graveyard/moor.png"));
            case "desert" -> files.add("scripts/bazaar.gd");
            case "ruins2" -> files.addAll(List.of("scripts/second_city.gd","scripts/city_gates.gd","assets/worlds/ruins2/roads.png"));
        }
        var sha=MessageDigest.getInstance("SHA-256");
        for (String file:files) {
            try (var in=new DigestInputStream(Files.newInputStream(PROJECT.resolve(file)),sha)) {
                in.transferTo(OutputStream.nullOutputStream());
            }
        }
        return HexFormat.of().formatHex(sha.digest());
    }

    private static void export(String id,Path stage,boolean changed) throws Exception {
        var command=new ArrayList<>(List.of(System.getenv().getOrDefault("GODOT","godot"),
                "--headless","--fixed-fps","60","--script","tools/export_navigation.gd",
                "--","--temporary-bag"));
        if (!id.equals("town")) command.add("--region="+id);
        if (changed) command.addAll(List.of("--rebake","--no-nav-cache","--no-stitch-cache"));
        System.out.println(id+": exporting"+(changed ? " (new or changed inputs, rebuilding geometry)" : ""));
        Path log=Path.of("build",id+".log").toAbsolutePath();
        var pb=new ProcessBuilder(command).directory(PROJECT.toFile())
                .redirectErrorStream(true).redirectOutput(log.toFile());
        pb.environment().put("NAV_EXPORT_DIR",stage.toAbsolutePath().toString());
        var process=pb.start();
        try {
            if (!process.waitFor(5,java.util.concurrent.TimeUnit.MINUTES))
                throw new IOException("Export timeout: "+log);
            String output=Files.readString(log);
            if (process.exitValue()!=0 || output.contains("ERROR:") || !output.contains("EXPORTED "+id+" "))
                throw new IOException("Export failed: "+log);
        } finally {
            if (process.isAlive()) process.destroyForcibly();
        }
    }

    static Map<String,NavigationMap> publish(Path stage,Path cache) throws IOException {
        var loaded=new LinkedHashMap<String,NavigationMap>();
        for (String id:REGIONS) {
            Path candidate=stage.resolve(id+".nav");
            var map=NavigationMap.load(candidate);
            if (!map.region().equals(id) || !Files.isRegularFile(stage.resolve(id+".sha256")))
                throw new IOException("Unexpected export for "+id);
            if (map.portal()==null)
                throw new IOException("Unreachable teleporter in "+id);
            loaded.put(id,map);
        }
        for (String id:REGIONS) {
            String result=replaceIfChanged(stage,cache,id+".nav");
            replaceIfChanged(stage,cache,id+".sha256");
            System.out.printf("%s: %s (%d surfaces)%n",id,result,loaded.get(id).size());
        }
        return Collections.unmodifiableMap(loaded);
    }

    private static String replaceIfChanged(Path stage,Path cache,String name) throws IOException {
        Path candidate=stage.resolve(name), target=cache.resolve(name);
        boolean exists=Files.exists(target);
        if (exists && Files.mismatch(candidate,target)==-1) return "unchanged";
        Files.move(candidate,target,ATOMIC_MOVE,REPLACE_EXISTING);
        return exists ? "updated" : "created";
    }
}
