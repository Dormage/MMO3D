package com.example.mmo.game;

import com.example.mmo.application.InventoryService;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import com.google.gson.JsonParser;
import java.nio.file.*;
import java.util.Map;

/** Run from server after exporting Second City, optionally passing a fresh .nav path. */
public final class SmugglerTest {
    public static void main(String[] args) throws Exception {
        var city = NavigationMap.load(Path.of(args.length == 0 ? "maps/ruins2.nav" : args[0]));
        var world = new World(Map.of("ruins2",city));
        var file = Files.createTempDirectory(Path.of("build"), "camp-").resolve("db.sqlite");
        try {
            var store = new PlayerStore(file);
            int id = store.list(store.authenticate("Courier","sample",true)).getFirst().id();
            world.spawn(id,"ruins2");
            var bag = new InventoryService(id,world,store);
            var state = JsonParser.parseString(bag.snapshot("")).getAsJsonObject().getAsJsonObject("state");
            var shield = state.getAsJsonObject("slots").getAsJsonObject("0");
            String sale = """
                {"action":"sell","station":101,"rev":%d,"src":"0","uid":%d}
                """.formatted(state.get("rev").getAsInt(),shield.get("uid").getAsLong());
            if (bag.request(sale).isEmpty()) throw new AssertionError("Sold from spawn");
            var chief = city.services().get(101);
            if (chief == null) throw new AssertionError("Re-export Second City");
            var point = city.point(city.nearest(chief,2200,400));
            world.despawn(id);
            world.restore(id,"ruins2",new MovementState.Location(point,point,0));
            if (world.nearService(id,103) || city.services().containsKey(103)) throw new AssertionError("Bank at camp");
            var error = bag.request(sale);
            if (!error.isEmpty()) throw new AssertionError(error);
            var saved = new InventoryService(id,world,store);
            var after = JsonParser.parseString(saved.snapshot("")).getAsJsonObject().getAsJsonObject("state");
            if (after.getAsJsonObject("slots").has("0") || after.get("gold").getAsInt()<=state.get("gold").getAsInt())
                throw new AssertionError("Sale not persisted");
            System.out.println("Camp sale, range, persistence and bank exclusion passed");
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(file.getParent());
        }
    }
}
