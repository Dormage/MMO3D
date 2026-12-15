package com.example.mmo.game;

import java.util.Objects;

public final class WorldPosition {
    private final int x;
    private final int y;

    public WorldPosition(int x, int y) {
        this.x = x;
        this.y = y;
    }

    public int x() {
        return x;
    }

    public int y() {
        return y;
    }

    public long distanceSquared(WorldPosition other) {
        long dx = (long) x - other.x;
        long dy = (long) y - other.y;
        return dx * dx + dy * dy;
    }

    public int chebyshevDistance(WorldPosition other) {
        return Math.max(Math.abs(x - other.x), Math.abs(y - other.y));
    }

    public Position tilePosition() {
        return new Position(
                Math.floorDiv(x, WorldCoord.TILE_SCALE),
                Math.floorDiv(y, WorldCoord.TILE_SCALE)
        );
    }

    public static WorldPosition centerOfTile(Position tile) {
        return new WorldPosition(
                tile.getX() * WorldCoord.TILE_SCALE + WorldCoord.TILE_SCALE / 2,
                tile.getY() * WorldCoord.TILE_SCALE + WorldCoord.TILE_SCALE / 2
        );
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof WorldPosition other)) return false;
        return x == other.x && y == other.y;
    }

    @Override
    public int hashCode() {
        return Objects.hash(x, y);
    }

    @Override
    public String toString() {
        return "World(" + (x / (double) WorldCoord.TILE_SCALE) + ", " + (y / (double) WorldCoord.TILE_SCALE) + ")";
    }
}
