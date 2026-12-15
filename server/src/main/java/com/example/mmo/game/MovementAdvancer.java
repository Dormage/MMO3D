package com.example.mmo.game;

/** Spend the legacy horizontal movement budget once per simulation tick. */
public final class MovementAdvancer {
    private MovementAdvancer() {}

    static MovementAdvanceResult advance(MovementState state, long tick) {
        Position before = state.getTilePosition();
        int budget = state.getSpeedMilliTilesPerSecond() / GameTiming.SERVER_TPS;
        while (budget > 0 && state.isMoving()) {
            budget = state.advanceEdge(budget, tick);
        }
        return new MovementAdvanceResult(state.getWorldPosition(), state.getTilePosition(),
                !before.equals(state.getTilePosition()), !state.isMoving());
    }
}
