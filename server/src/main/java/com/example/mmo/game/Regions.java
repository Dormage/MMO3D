package com.example.mmo.game;

import java.util.List;

/** Stable wire codes. Town and Wetlands keep their existing IDs. */
public final class Regions {
    private Regions() {}
    public static final List<String> ALL = List.of("town","wetlands","island","graveyard","desert","ruins2","pines","sobioor","dragon_lair");
    public static int code(String name) { return ALL.indexOf(name) + 1; }
    public static String name(int code) {
        return code > 0 && code <= ALL.size() ? ALL.get(code - 1) : "";
    }
}
