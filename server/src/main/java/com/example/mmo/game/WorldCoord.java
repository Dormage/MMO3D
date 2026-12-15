package com.example.mmo.game;

public final class WorldCoord {
    public static final int TILE_SCALE = 1000;

    private WorldCoord() {
    }

    public static int rangeMilliTiles(int tileRange) {
        return Math.max(0, tileRange) * TILE_SCALE + TILE_SCALE / 2;
    }

    public static int searchRadiusTiles(int rangeMilliTiles) {
        return Math.max(1, (rangeMilliTiles + TILE_SCALE - 1) / TILE_SCALE);
    }
}
