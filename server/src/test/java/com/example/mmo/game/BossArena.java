package com.example.mmo.game;

import com.example.mmo.game.navigation.NavigationMap;
import java.util.Random;

/** Fixed seed, same island groups and arena positions used by the live server. */
public final class BossArena {
    public static MonsterPopulation create(NavigationMap map) {
        var groups=new com.google.gson.Gson().fromJson(read(),MonsterPopulation.Group[].class);
        return new MonsterPopulation(map,groups,new Random(42));
    }
    private static com.google.gson.JsonArray read() {
        try {
            return com.google.gson.JsonParser.parseString(java.nio.file.Files.readString(
                java.nio.file.Path.of("monsters.json"))).getAsJsonObject().getAsJsonArray("island");
        } catch(java.io.IOException e) { throw new java.io.UncheckedIOException(e); }
    }
}
