package com.example.mmo.game;

import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.game.navigation.NavigationMap.Point;
import com.example.mmo.server.event.*;
import com.example.mmo.server.event.game.*;

import java.nio.file.*;
import java.util.*;

public final class MovementTest {
    private final World world;
    private final ServerEventContext context;
    private final GameLoop loop;
    private long clock = 1000;

    MovementTest(Map<String,NavigationMap> maps) {
        world = new World(maps);
        context = new ServerEventContext(world);
        loop = new GameLoop(context);
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private void tick() {
        loop.tick(clock);
        clock += 10;
    }

    private void ordering() {
        List<String> trace = new ArrayList<>();
        class Probe extends AbstractServerEvent {
            final String label;
            Probe(String label, UUID parent, long when) {
                super(parent, when);
                this.label = label;
            }
            public List<ServerEvent> ingest(ServerEventContext ctx) {
                trace.add(label);
                return List.of();
            }
        }
        var root = new Probe("root", null, 1000) {
            @Override public List<ServerEvent> ingest(ServerEventContext ctx) {
                super.ingest(ctx);
                var child = new Probe("child", getEventId(), 0);
                check(child.getParentEventId().equals(getEventId()), "parent id");
                return List.of(child);
            }
        };
        loop.enqueueEvent(new Probe("future", null, 1010));
        loop.enqueueEvent(root);
        loop.enqueueEvent(new Probe("equal", null, 1000));
        loop.enqueueEvent(new Probe("immediate", null, 0));
        tick();
        check(trace.equals(List.of("immediate","root","child","equal")), "event priority and FIFO");
        tick();
        check(trace.getLast().equals("future") && context.currentTimeMs()==1010, "deadline");
    }

    private MoveRequestedEvent request(long id, WorldPosition p) {
        var event = new MoveRequestedEvent(id, p);
        loop.enqueueEvent(event);
        return event;
    }

    private void commands() {
        loop.enqueueCommand(() -> {
            check(world.spawn(1,"wetlands")==World.Result.SPAWNED,"spawn");
            check(world.spawn(2,"town")==World.Result.SPAWNED,"spawn");
            check(world.spawn(1,"town")==World.Result.INVALID_SPAWN,"duplicate");
        });
        tick();
        var initial = world.snapshot(1);
        var target = new WorldPosition(-11250,-4750);
        var move = request(1,target);
        var blocked = request(2,new WorldPosition(-3750,6450));
        var unknown = request(3,target);
        check(!move.result().isDone() && !initial.moving(),"queued request mutated world");
        loop.enqueueEvent(new MovementTickEvent());
        tick();
        check(move.result().join()==World.Result.ACCEPTED,"move");
        check(blocked.result().join()==World.Result.REJECTED,"town service footprint");
        check(unknown.result().join()==World.Result.UNKNOWN_PLAYER,"unknown");
        var first = world.snapshot(1);
        check(first.position().horizontal().distanceSquared(initial.position().horizontal())<=42*42,
                "duplicate tick spent twice");
        var bad = request(1,new WorldPosition(Integer.MIN_VALUE,0));
        request(2,new WorldPosition(250,-25750));
        tick();
        check(bad.result().join()==World.Result.REJECTED && world.snapshot(1).sequence()==first.sequence(),
                "invalid move replaced plan");
        check(world.snapshot(2).moving(),"second player");
        for (int i=0;i<5;i++) tick();
        var before = world.snapshot(1);
        loop.enqueueCommand(() -> world.stop(1, context.currentTick()));
        tick();
        var stopped = world.snapshot(1);
        check(stopped.position().equals(before.position()) && stopped.owner()==MovementOwner.NONE,
                "stop snaps");
        tick();
        check(world.snapshot(1).equals(stopped),"drift");
        request(1,initial.position().horizontal());
        tick();
        check(world.snapshot(1).position().horizontal().distanceSquared(stopped.position().horizontal())<=42*42,
                "resume snaps "+stopped+" -> "+world.snapshot(1));
        request(1,target);
        tick();
        untilArrival(1,target);
        check(!MovementOwner.canOverride(MovementOwner.MANUAL,MovementOwner.FORCED),"owner priority");
    }

    // Two rounded millimetre positions can differ by up to sqrt(2) mm beyond the 40 mm budget.
    private void untilArrival(long id, WorldPosition goal) {
        for (int i=0; i<10000 && world.snapshot(id).moving(); i++) {
            var a=world.snapshot(id);
            tick();
            var b=world.snapshot(id);
            check(b.position().horizontal().distanceSquared(a.position().horizontal())<=42*42,
                    "overspeed "+a+" -> "+b);
            check(Math.abs(b.position().height()-a.position().height())<=42,"height discontinuity");
        }
        var end=world.snapshot(id);
        check(!end.moving() && end.owner()==MovementOwner.NONE && end.position().horizontal().equals(goal),
                "arrival "+end+" wanted "+goal);
    }

    private static Point parse(String token) {
        String[] parts=token.split(",");
        return new Point(Integer.parseInt(parts[0]),Integer.parseInt(parts[2]),Integer.parseInt(parts[1]));
    }

    private void travel(long id, Point target) {
        if (world.snapshot(id).position().equals(target)) return;
        var event=request(id,target.horizontal());
        tick();
        check(event.result().join()==World.Result.ACCEPTED,"rejected "+target);
        untilArrival(id,target.horizontal());
        check(world.snapshot(id).position().equals(target),"arrival height");
    }

    private void routes(String region) throws Exception {
        long id=10;
        loop.enqueueCommand(() -> world.spawn(id,region));
        tick();
        int count=0;
        for (String line:Files.readAllLines(Path.of("build",region+".routes"))) {
            String[] fields=line.split(" ");
            travel(id,parse(fields[1]));
            travel(id,parse(fields[fields.length-1]));
            count++;
        }
        int expected=switch(region) {
            case "town" -> 30+2*world.map(region).services().size();
            case "wetlands" -> 22;
            case "ruins2" -> 2 * (1 + 5); // Raised bridge and five destinations, both ways.
            default -> throw new IllegalArgumentException(region);
        };
        check(count==expected,"route coverage "+region);
        System.out.println(region+" authoritative routes="+count+" ticks="+loop.getTickCount());
    }

    public static void main(String[] args) throws Exception {
        var maps=new LinkedHashMap<String,NavigationMap>();
        for (String region:List.of("town","wetlands","ruins2"))
            maps.put(region,NavigationMap.load(Path.of("maps",region+".nav")));
        var island=NavigationMap.load(Path.of("maps/island.nav"));
        var field=new World(Map.of("island",island));
        check(field.spawn(1,"island")==World.Result.SPAWNED,"Island spawn");
        for(var goal:List.of(new WorldPosition(-5250,2750),new WorldPosition(-2750,-9750),
                new WorldPosition(10750,-750),new WorldPosition(10750,7250),
                new WorldPosition(21000,-28000),new WorldPosition(21000,21000),
                new WorldPosition(-6750,5250))) {
            int cell=island.clickSurface(goal);
            check(cell>=0 && island.point(cell).horizontal().distanceSquared(goal)<=700L*700,"Island click "+goal);
            check(field.move(1,goal,1)==World.Result.ACCEPTED,"Unreachable island grass "+goal);
        }
        check(island.clickSurface(new WorldPosition(65000,12000))<0,"Outside island");
        var tests=new MovementTest(maps);
        tests.ordering();
        tests.commands();
        for (String region:maps.keySet()) new MovementTest(maps).routes(region);
        System.out.println("Event and authoritative movement tests passed");
    }
}
