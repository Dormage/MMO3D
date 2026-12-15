package com.example.mmo.game;

public enum MovementOwner {
    NONE,
    MONSTER_AI,
    PENDING_INTERACTION,
    COMBAT_CHASE,
    MANUAL,
    FORCED;

    public static int priority(MovementOwner owner) {
        return switch (owner) {
            case FORCED -> 5;
            case MANUAL -> 4;
            case COMBAT_CHASE -> 3;
            case PENDING_INTERACTION -> 2;
            case MONSTER_AI -> 1;
            case NONE -> 0;
        };
    }

    public static boolean canOverride(MovementOwner incoming, MovementOwner current) {
        return priority(incoming) >= priority(current);
    }
}
