package com.example.mmo.game;

import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.game.navigation.NavigationMap.Point;

import java.util.*;

/** In-memory players, owned by a single loop. Use an enqueued command for live reads. */
public final class World {
    public static final int PLAYER_SPEED = 4;
    public enum Result { SPAWNED, ACCEPTED, STOPPED, UNKNOWN_PLAYER, INVALID_SPAWN, REJECTED }
    public record Snapshot(long id, String region, Point position, MovementOwner owner,
                           long sequence, long lastUpdateTick, boolean moving) {}
    private record Player(String region, MovementState movement) {
        Snapshot snapshot(long id) {
            return new Snapshot(id, region, movement.position(), movement.getOwner(),
                    movement.getMovementSequence(), movement.getLastMovementUpdateTick(), movement.isMoving());
        }
    }

    private final Map<String, NavigationMap> maps;
    private final Map<String, NavigationMap.Portal> gates = new HashMap<>();
    private final Map<String, MovementPlanner> planners = new HashMap<>();
    private final Map<Long, Player> players = new LinkedHashMap<>();

    public World(Map<String, NavigationMap> maps) {
        this.maps = new HashMap<>(maps);
        maps.forEach((id, map) -> {
            planners.put(id, new MovementPlanner(map));
            if (map.services().containsKey(108)) gates.put(id,Objects.requireNonNull(map.portal(),"No reachable gate in "+id));
        });
    }

    public void enterCourt(long id,int side) {
        if(!maps.containsKey("arena")) {
            try {
                var map=NavigationMap.load(java.nio.file.Path.of("maps/arena.nav"));
                maps.put("arena",map);
                planners.put("arena",new MovementPlanner(map));
            } catch(java.io.IOException e) { throw new java.io.UncheckedIOException(e); }
        }
        var grid=maps.get("arena");
        var p=grid.point(grid.nearest(new Point(side*250,side*20250,0),750,500));
        players.put(id,new Player("arena",new MovementState(p,PLAYER_SPEED)));
    }

    public NavigationMap map(String region) { return maps.get(region); }

    public Result spawn(long id, String region) {
        NavigationMap map = maps.get(region);
        if (id <= 0 || map == null || players.containsKey(id)) return Result.INVALID_SPAWN;
        int spawn = map.nearest(map.spawn(), 750, 500);
        if (spawn < 0) return Result.INVALID_SPAWN;
        players.put(id, new Player(region, new MovementState(map.point(spawn), PLAYER_SPEED)));
        return Result.SPAWNED;
    }

    public MovementState.Location location(long id) {
        return players.get(id).movement.location();
    }

    public Result restore(long id, String region, MovementState.Location location) {
        var result = spawn(id, region);
        if (result != Result.SPAWNED || location == null) return result;
        var map = maps.get(region);
        // Revalidate both ends after a rebake. Never resume an old destination.
        int a = map.surface(location.start(), 250);
        int b = map.surface(location.end(), 250);
        if (a < 0) return result;
        var state = new MovementState(map.point(a), PLAYER_SPEED);
        if (map.canStep(a, b)) state.restoreEdge(map.point(b), location.progress());
        players.put(id, new Player(region, state));
        return result;
    }

    public Point portal(String region) {
        return gates.containsKey(region) ? gates.get(region).position() : null;
    }

    public Point approach(String region) {
        return gates.get(region).approach();
    }

    @FunctionalInterface
    public interface SaveArrival {
        void persist(String origin, String destination, Point spawn) throws java.sql.SQLException;
    }

    /** Validate and save on the simulation thread before exposing the new region to peers. */
    public boolean teleport(long id, String origin, String destination, SaveArrival save)
            throws java.sql.SQLException {
        var player = players.get(id);
        var map = maps.get(destination);
        if (player == null || !player.region.equals(origin) || map == null ||
                origin.equals("town") == destination.equals("town") ||
                !nearService(id,108) || portal(destination) == null) return false;
        int spawn = map.nearest(map.spawn(),750,500);
        if (spawn < 0) return false;
        var point = map.point(spawn);
        save.persist(player.region,destination,point);
        players.put(id,new Player(destination,new MovementState(point,PLAYER_SPEED)));
        return true;
    }

    private final Map<String,NpcLayout> npcs=new HashMap<>();
    public void enableNpcs(String region,java.nio.file.Path directory) throws java.io.IOException {
        npcs.put(region,new NpcLayout(map(region),directory));
    }
    public NpcLayout npcs(String region) { return npcs.get(region); }

    public boolean nearService(long id, int service) {
        var player = players.get(id);
        if (player == null) return false;
        var layout=npcs.get(player.region);
        var station=service==108 ? portal(player.region) : layout==null ?
                maps.get(player.region).services().get(service) : layout.service(service);
        return station != null && distanceSquared(player.movement.position(), station) <= 2450L * 2450;
    }

    public boolean nearNpc(long id, int npc) {
        var player = players.get(id);
        if (player == null) return false;
        var layout = npcs.get(player.region);
        var actor = layout == null ? null : layout.actor(npc);
        return actor != null && distanceSquared(player.movement.position(), actor) <= 2450L * 2450;
    }

    private static long distanceSquared(Point a, Point b) {
        long rise = (long)a.height() - b.height();
        return a.horizontal().distanceSquared(b.horizontal()) + rise * rise;
    }

    public boolean canCollect(long id, String region, Point point, Point anchor) {
        var player = players.get(id);
        if (!player.region.equals(region) || distanceSquared(player.movement.position(), point) > 3000L * 3000)
            return false;
        return clear(region,player.movement.anchor(),anchor);
    }

    public boolean clear(String region,Point start,Point anchor) {
        return clearSegment(maps.get(region),start,anchor);
    }

    static boolean clearSegment(NavigationMap map,Point start,Point anchor) {
        int a = map.surface(start, 0), b = map.surface(anchor, 0);
        if (a < 0 || b < 0) return false;
        // Walk the straight segment through the exported collision grid.
        int steps = Math.max(Math.abs(anchor.x()-start.x()), Math.abs(anchor.y()-start.y())) / 500;
        for (int i = 1; i <= steps; i++) {
            double t = (double)i / steps;
            var sample = new Point((int)Math.round(start.x() + t*(anchor.x()-start.x())),
                    (int)Math.round(start.y() + t*(anchor.y()-start.y())),
                    (int)Math.round(start.height() + t*(anchor.height()-start.height())));
            int next = map.surface(sample, 450);
            if (!map.canStep(a, next)) return false;
            a = next;
        }
        return a == b;
    }

    public Point anchor(long id) { return players.get(id).movement.anchor(); }

    public boolean approachResource(long id,Point target,long tick) {
        var p=players.get(id);
        return planners.get(p.region).approachResource(p.movement,target.horizontal(),tick);
    }

    public boolean chase(long id,Point target,long tick) {
        var p=players.get(id);
        return planners.get(p.region).requestMovement(p.movement,MovementOwner.COMBAT_CHASE,target.horizontal(),tick);
    }

    public boolean push(long id,Point source,long tick) {
        Player player=players.get(id);
        return player.movement.push(maps.get(player.region),source,tick);
    }

    public void relocate(long id,Point dest) {
        var p=players.get(id);
        var map=maps.get(p.region);
        if(map.surface(dest,0)>=0 && clear(p.region,p.movement.anchor(),dest))
            players.put(id,new Player(p.region,new MovementState(dest,PLAYER_SPEED)));
    }

    public void revive(long id) {
        var region=players.get(id).region;
        players.remove(id);
        spawn(id,region);
    }

    public void speed(long id,int percent) {
        players.get(id).movement.speedPercent=Math.clamp(percent,20,250);
    }

    public Result move(long id, WorldPosition destination, long tick) {
        Player player = players.get(id);
        if (player == null) return Result.UNKNOWN_PLAYER;
        return planners.get(player.region).requestMovement(player.movement, MovementOwner.MANUAL, destination, tick)
                ? Result.ACCEPTED : Result.REJECTED;
    }

    public List<Point> remainingRoute(long id) {
        return players.get(id).movement.snapshotWorldWaypoints();
    }

    public Result stop(long id, long tick) {
        Player player = players.get(id);
        if (player == null) return Result.UNKNOWN_PLAYER;
        if (!MovementOwner.canOverride(MovementOwner.MANUAL, player.movement.getOwner())) return Result.REJECTED;
        player.movement.stopMoving(tick);
        return Result.STOPPED;
    }

    public void despawn(long id) { players.remove(id); }

    public Snapshot snapshot(long id) {
        Player player = players.get(id);
        return player == null ? null : player.snapshot(id);
    }

    public List<Long> movingPlayers() {
        List<Long> ids = new ArrayList<>();
        players.forEach((id, player) -> {
            if (player.movement.isMoving()) ids.add(id);
        });
        return ids;
    }

    public boolean advance(long id, long tick) {
        Player player = players.get(id);
        if (player == null || !player.movement.isMoving() || !player.movement.beginAdvance(tick)) return false;
        return MovementAdvancer.advance(player.movement, tick).arrived();
    }
}
