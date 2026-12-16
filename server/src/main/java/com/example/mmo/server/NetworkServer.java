package com.example.mmo.server;

import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.application.MovementDispatcher;
import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationBootstrap;
import com.example.mmo.network.*;
import com.example.mmo.protocol.*;
import com.example.mmo.server.event.*;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.file.Path;
import java.util.concurrent.CountDownLatch;

public final class NetworkServer {
    static InetSocketAddress listener(String[] args) throws Exception {
        int port = 8088;
        String host = "127.0.0.1";
        int i = 0;
        if (i < args.length && !args[i].equals("--bind")) port = Integer.parseInt(args[i++]);
        if (i + 2 == args.length && args[i].equals("--bind")) {
            host = args[i+1];
            i += 2;
        }
        if (i != args.length || port < 1 || port > 65535 || !host.matches("[0-9]{1,3}([.][0-9]{1,3}){3}"))
            throw new IllegalArgumentException("Usage: ./server/run.sh --online [port] [--bind private-IPv4]");
        var address = InetAddress.getByName(host);
        if (!address.isSiteLocalAddress() && !address.isLoopbackAddress())
            throw new IllegalArgumentException("Bind to a private LAN or loopback address");
        return new InetSocketAddress(address,port);
    }

    public static void main(String[] args) throws Exception {
        var address = listener(args);
        System.setProperty("mmo.port",Integer.toString(address.getPort()));
        var world = new World(NavigationBootstrap.start(Path.of("maps")));
        var metrics = new EventMetricsService();
        var loop = new GameLoop(new ServerEventContext(world, metrics));
        var store = new PlayerStore(Path.of(System.getProperty("mmo.data", "data"), "mmo3d.sqlite"));
        var dispatcher = new MovementDispatcher(loop, world, store);
        loop.addTickListener(dispatcher);
        int dashboardPort=Integer.getInteger("mmo.dashboard.port",9090);
        var dashboard = new LocalAdminServer(dispatcher,store,metrics,
                Path.of(System.getProperty("mmo.data", "data"), "mmo3d.sqlite"),dashboardPort);
        var socket = new GameWebSocketServer(address, new ConnectionRegistry(), dispatcher,
                new PacketDecoder(), new PacketEncoder());
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try { socket.stop(1000); }
            catch (InterruptedException e) { Thread.currentThread().interrupt(); }
            dashboard.close();
            loop.stop();
            dispatcher.shutdown();
            metrics.close();
        }));
        socket.startAndWait();
        metrics.start();
        loop.start();
        dashboard.start();
        new CountDownLatch(1).await();
    }
}
