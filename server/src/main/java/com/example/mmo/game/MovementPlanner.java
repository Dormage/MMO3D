package com.example.mmo.game;

import com.example.mmo.game.navigation.MovementPathfinder;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.game.navigation.NavigationMap.Point;
import java.util.List;

/** One reusable A* workspace per region on the game thread. */
final class MovementPlanner {
    private final NavigationMap map;
    private final MovementPathfinder finder;

    MovementPlanner(NavigationMap map) {
        this.map = map;
        finder = new MovementPathfinder(map);
    }

    boolean requestMovement(MovementState state, MovementOwner owner, WorldPosition destination, long tick) {
        if (!MovementOwner.canOverride(owner, state.getOwner())) return false;
        int goal = owner == MovementOwner.MANUAL ? map.clickSurface(destination) : map.uniqueSurface(destination);
        if (goal < 0) return false;
        int start = map.surface(state.anchor(), 0);
        List<Point> path = finder.findPath(start, goal, 100_000);
        if (path.isEmpty()) return false;
        state.startMovingAlong(owner, path, tick);
        return true;
    }
}
