package com.example.mmo.server;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationBootstrap;
import com.example.mmo.server.event.*;
import com.example.mmo.server.event.game.MoveRequestedEvent;

import java.io.*;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.util.concurrent.*;
import java.util.function.Supplier;

/** Local operator console. The console thread never reads or mutates a live player directly. */
public final class OfflineServer {
    private static final String HELP = "spawn ID town|wetlands  |  move ID X Z (metres)  |  stop ID  |  status ID  |  quit";
    private final World world;
    private final ServerEventContext context;
    private final GameLoop loop;

    private OfflineServer(World world, EventMetricsService metrics) {
        this.world = world;
        context = new ServerEventContext(world, metrics);
        loop = new GameLoop(context);
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 1 || (args.length == 1 && !args[0].equals("--demo"))) {
            throw new IllegalArgumentException("Usage: server/run.sh [--demo]");
        }
        var world = new World(NavigationBootstrap.start(Path.of("maps")));
        try (var metrics = new EventMetricsService()) {
            metrics.start();
            var server = new OfflineServer(world, metrics);
            server.loop.start();
            try {
                System.out.println("Offline server running at " + GameLoop.TICKS_PER_SECOND + " TPS");
                if (args.length == 1) server.demo();
                else server.console();
            } finally {
                server.loop.stop();
            }
        }
    }

    private <T> T onLoop(Supplier<T> command) throws Exception {
        var reply = new CompletableFuture<T>();
        loop.enqueueCommand(() -> {
            try {
                reply.complete(command.get());
            } catch (RuntimeException e) {
                reply.completeExceptionally(e);
            }
        });
        return reply.get(5, TimeUnit.SECONDS);
    }

    private World.Result move(long id, WorldPosition destination) throws Exception {
        var request = new MoveRequestedEvent(id, destination);
        loop.enqueueEvent(request);
        return request.result().get(5, TimeUnit.SECONDS);
    }

    private static int milli(String metres) {
        return new BigDecimal(metres).movePointRight(3).intValueExact();
    }

    private void console() throws Exception {
        var reader = new BufferedReader(new InputStreamReader(System.in));
        System.out.println(HELP);
        for (String line; (line = reader.readLine()) != null;) {
            String[] words = line.strip().split("\\s+");
            if (words[0].equals("quit")) return;
            try {
                int expected = switch (words[0]) {
                    case "spawn" -> 3;
                    case "move" -> 4;
                    case "stop", "status" -> 2;
                    default -> -1;
                };
                if (words.length != expected) throw new IllegalArgumentException();
                long id = Long.parseLong(words[1]);
                switch (words[0]) {
                    case "spawn" -> System.out.println(onLoop(() -> world.spawn(id, words[2])));
                    case "move" -> System.out.println(move(id, new WorldPosition(milli(words[2]), milli(words[3]))));
                    case "stop" -> System.out.println(onLoop(() -> world.stop(id, context.currentTick())));
                    case "status" -> System.out.println(onLoop(() -> world.snapshot(id)));
                }
            } catch (IllegalArgumentException | ArithmeticException e) {
                System.out.println(HELP);
            }
        }
    }

    private void demo() throws Exception {
        System.out.println(onLoop(() -> world.spawn(1, "wetlands")));
        if (move(1, new WorldPosition(-11250, -4750)) != World.Result.ACCEPTED)
            throw new IllegalStateException("Demo route was rejected");
        for (int i = 0; i < 60; i++) {
            var player = onLoop(() -> world.snapshot(1));
            System.out.println(player);
            if (!player.moving()) {
                if (!player.position().horizontal().equals(new WorldPosition(-11250, -4750)))
                    throw new IllegalStateException("Wrong destination");
                System.out.println("Arrived at Eye Flower");
                return;
            }
            Thread.sleep(250);
        }
        throw new IllegalStateException("Demo timed out");
    }
}
