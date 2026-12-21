package com.example.mmo.game;

import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.game.navigation.NavigationMap.Point;

import java.util.ArrayDeque;
import java.util.List;

/** Legacy world-waypoint state adapted to the exported surfaces. Mutation is
 * confined to the game loop. A stopped player can still be partway along an edge. */
public final class MovementState {
    private final ArrayDeque<Point> waypoints = new ArrayDeque<>();
    int speedPercent=100;
    private final int speedMilliTilesPerSecond;
    private MovementOwner owner = MovementOwner.NONE;
    private long movementSequence;
    private long lastMovementUpdateTick = -1;
    private long lastAdvanceTick = -1;
    private Point position;
    private Point from;
    private Point toward;
    private int progress;

    MovementState(Point initial, int tilesPerSecond) {
        if (tilesPerSecond <= 0) throw new IllegalArgumentException("Invalid speed");
        speedMilliTilesPerSecond = Math.multiplyExact(tilesPerSecond, WorldCoord.TILE_SCALE);
        position = from = initial;
    }

    public record Location(Point start, Point end, int progress) {}

    Location location() { return new Location(from, toward == null ? from : toward, progress); }

    void restoreEdge(Point end, int distance) {
        if (distance <= 0) return;
        toward = end;
        if (distance >= edgeLength()) {
            toward = null;
            return;
        }
        waypoints.add(end);
        advanceEdge(distance, 0);
        waypoints.clear();
    }

    public Point position() { return position; }
    public WorldPosition getWorldPosition() { return position.horizontal(); }
    public Position getTilePosition() { return getWorldPosition().tilePosition(); }
    public boolean isMoving() { return !waypoints.isEmpty(); }
    public long getMovementSequence() { return movementSequence; }
    public long getLastMovementUpdateTick() { return lastMovementUpdateTick; }
    public MovementOwner getOwner() { return owner; }
    public int getSpeedMilliTilesPerSecond() { return owner==MovementOwner.FORCED ? speedMilliTilesPerSecond*10 : speedMilliTilesPerSecond*speedPercent/100; }
    public List<Point> snapshotWorldWaypoints() { return List.copyOf(waypoints); }

    Point nextStep() { return waypoints.peekFirst(); }
    Point goal() { return waypoints.peekLast(); }

    Point anchor() {
        return toward != null && progress * 2 >= edgeLength() ? toward : from;
    }

    // Only the planner supplies paths, including the verified start node.
    void startMovingAlong(MovementOwner incoming, List<Point> path, long tick) {
        waypoints.clear();
        waypoints.addAll(path);
        if (toward == null) {
            waypoints.removeFirst();
        } else {
            // Complete or reverse the current edge before taking any new turn.
            // If A* immediately crosses this same edge, skip the redundant detour.
            Point first = waypoints.getFirst();
            Point other = first.equals(from) ? toward : from;
            if (path.size() > 1 && path.get(1).equals(other)) waypoints.removeFirst();
            if (waypoints.getFirst().equals(from)) {
                progress = edgeLength() - progress;
                Point swap = from;
                from = toward;
                toward = swap;
            }
        }
        owner = isMoving() ? incoming : MovementOwner.NONE;
        movementSequence++;
        lastMovementUpdateTick = tick;
    }

    // Trace the knockback ray cell by cell. A* could round a corner or cross
    // a disconnected floor, and regular movement can be suspended by stun.
    boolean push(NavigationMap map,Point source,long tick) {
        return push(map,source,tick,p->false);
    }

    boolean push(NavigationMap map,Point source,long tick,java.util.function.Predicate<Point> blocked) {
        double dx=position.x()-source.x(), dz=position.y()-source.y();
        double length=Math.hypot(dx,dz);
        if(length==0) return false;
        var start=anchor();
        int last=map.surface(start,0);
        var path=new java.util.ArrayList<Point>();
        path.add(start);
        for(int mm=250;mm<=3000;mm+=250) {
            var previous=path.getLast();
            var sample=new Point(start.x()+(int)Math.round(mm*dx/length),
                    start.y()+(int)Math.round(mm*dz/length),previous.height());
            int next=map.surface(sample,500);
            if(next==last) continue;
            if(!map.canStep(last,next)) break;
            Point dest=map.point(next);
            if(blocked.test(dest) || dest.horizontal().distanceSquared(position.horizontal())>3000L*3000) break;
            path.add(dest);
            last=next;
        }
        if(path.size()>1) startMovingAlong(MovementOwner.FORCED,path,tick);
        else stopMoving(tick);
        return path.size()>1;
    }

    void stopMoving(long tick) {
        if (isMoving()) movementSequence++;
        waypoints.clear();
        owner = MovementOwner.NONE;
        lastMovementUpdateTick = tick;
    }

    private int edgeLength() {
        return (int) Math.ceil(Math.sqrt(from.horizontal().distanceSquared(toward.horizontal())));
    }

    private int interpolate(int a, int b, int length) {
        return a + (int) Math.round((double) (b - a) * progress / length);
    }

    boolean beginAdvance(long tick) {
        if (tick <= lastAdvanceTick) return false;
        lastAdvanceTick = tick;
        return true;
    }

    int advanceEdge(int budget, long tick) {
        toward = waypoints.getFirst();
        int length = edgeLength();
        int used = Math.min(budget, length - progress);
        progress += used;
        if (progress == length) {
            position = from = waypoints.removeFirst();
            toward = null;
            progress = 0;
            if (!isMoving()) {
                owner = MovementOwner.NONE;
                movementSequence++;
            }
        } else {
            position = new Point(interpolate(from.x(), toward.x(), length),
                    interpolate(from.y(), toward.y(), length),
                    interpolate(from.height(), toward.height(), length));
        }
        lastMovementUpdateTick = tick;
        return budget - used;
    }
}
