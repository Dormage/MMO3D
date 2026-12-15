package com.example.mmo.game;

public record MovementAdvanceResult(
        WorldPosition worldPosition,
        Position tilePosition,
        boolean tileChanged,
        boolean arrived
) {
}
