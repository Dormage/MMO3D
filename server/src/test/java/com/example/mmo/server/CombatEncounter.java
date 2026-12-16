package com.example.mmo.server;

import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.application.MovementDispatcher;
import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.network.*;
import com.example.mmo.protocol.*;
import com.example.mmo.server.event.*;
import java.net.InetSocketAddress;
import java.nio.file.*;
import java.util.*;

/** Loopback combat tests with a fresh BossTest --fixtures database. */
public final class CombatEncounter {
    public static void main(String[] args) throws Exception {
        var maps=new HashMap<String,NavigationMap>();
        for(var region:Regions.ALL) maps.put(region,NavigationMap.load(Path.of("maps",region+".nav")));
        var world=new World(maps);
        var metrics=new EventMetricsService();
        var loop=new GameLoop(new ServerEventContext(world,metrics));
        var store=new PlayerStore(Path.of(args[0],"mmo3d.sqlite"));
        var dispatcher=new MovementDispatcher(loop,world,store);
        loop.addTickListener(dispatcher);
        var socket=new GameWebSocketServer(new InetSocketAddress("127.0.0.1",args.length>1?Integer.parseInt(args[1]):18931),new ConnectionRegistry(),dispatcher,new PacketDecoder(),new PacketEncoder());
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            try{socket.stop(1000);}catch(InterruptedException ignored){}
            loop.stop();dispatcher.shutdown();metrics.close();
        }));
        socket.startAndWait();metrics.start();loop.start();
    }
}
