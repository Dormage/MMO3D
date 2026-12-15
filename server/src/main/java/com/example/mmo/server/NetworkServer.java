package com.example.mmo.server;

import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.application.MovementDispatcher;
import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationBootstrap;
import com.example.mmo.network.*;
import com.example.mmo.protocol.*;
import com.example.mmo.server.event.*;
import java.nio.file.Path;
import java.util.concurrent.CountDownLatch;

public final class NetworkServer {
    public static void main(String[] args) throws Exception {
        int port = args.length == 0 ? 8088 : Integer.parseInt(args[0]);
        var world = new World(NavigationBootstrap.start(Path.of("maps")));
        var metrics = new EventMetricsService();
        var loop = new GameLoop(new ServerEventContext(world, metrics));
        var store = new PlayerStore(Path.of(System.getProperty("mmo.data", "data"), "mmo3d.sqlite"));
        var dispatcher = new MovementDispatcher(loop, world, store);
        loop.addTickListener(dispatcher);
        var socket = new GameWebSocketServer(port, new ConnectionRegistry(), dispatcher,
                new PacketDecoder(), new PacketEncoder());
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try { socket.stop(1000); }
            catch (InterruptedException e) { Thread.currentThread().interrupt(); }
            loop.stop();
            dispatcher.shutdown();
            metrics.close();
        }));
        socket.startAndWait();
        metrics.start();
        loop.start();
        new CountDownLatch(1).await();
    }
}
