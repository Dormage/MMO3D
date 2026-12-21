package com.example.mmo.server;

import com.example.mmo.application.MovementDispatcher;
import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.network.*;
import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.protocol.*;
import com.example.mmo.server.event.*;
import java.net.InetSocketAddress;
import java.nio.file.*;
import java.util.*;

/** Run only in the isolated copy created by test_cities.sh. */
public final class CityFixture {
    public static void main(String[] args) throws Exception {
        var maps=new HashMap<String,NavigationMap>();
        for(var region:Regions.ALL) maps.put(region,NavigationMap.load(Path.of("maps",region+".nav")));
        var world=new World(maps);
        var metrics=new EventMetricsService();
        var loop=new GameLoop(new ServerEventContext(world,metrics));
        var file=Files.createTempDirectory("cities-").resolve("test.sqlite");
        var store=new PlayerStore(file);
        boolean auction=args.length>2 && args[2].equals("--auction");
        boolean routes=args.length>2 && args[2].equals("--routes");
        var walkers=new ArrayList<Integer>();
        boolean targeting=args.length>2 && args[2].equals("--targeting");
        if(auction) System.out.println("DB "+file);
        var regions=args.length>1 ? List.of(args[1]) : List.of("town","ruins2");
        boolean party=args.length>2 && args[2].equals("--party");
        for(String city:regions) for(int i=0;i<(party?5:auction?3:2);i++) {
            int id=store.list(store.authenticate(city+i,"arena_test",true)).getFirst().id();
            walkers.add(id);
            var map=maps.get(city);
            if(auction) {
                var point=map.point(map.nearest(map.services().get(104),2300,400));
                store.travel(id,city,city,point);
                world.restore(id,city,new MovementState.Location(point,point,0));
                var service=new com.example.mmo.application.InventoryService(id,world,store);
                var bag=com.google.gson.JsonParser.parseString(service.snapshot("")).getAsJsonObject().getAsJsonObject("state");
                long rev=bag.get("rev").getAsLong();
                bag.addProperty("gold",500);
                bag.addProperty("rev",rev+1);
                if(!store.saveInventory(id,rev,bag.toString())) throw new IllegalStateException("Seed auction funds");
                world.despawn(id);
            }
            if(targeting) {
                var site=new NavigationMap.Point(20750,-14250,0);
                var origin=map.point(map.uniqueSurface(site.horizontal()));
                var start=new NavigationMap.Point(origin.x()-4000+i*2000,origin.y(),origin.height());
                store.travel(id,"town",city,map.point(map.nearest(start,2500,1500)));
                continue;
            }
            if(!city.equals("town")) store.travel(id,"town",city,map.point(map.nearest(map.spawn(),750,500)));
        }
        var dispatcher=new MovementDispatcher(loop,world,store);
        loop.addTickListener(dispatcher);
        loop.addTickListener(new TickListener(){
            long clear;
            public void onTick(long tick){
                if(routes) {
                    // Stage the pair between crossings in this isolated fixture only.
                    var request=Path.of("stage");
                    if(tick%5==0 && Files.exists(request)) {
                        try {
                            var xyz=Files.readString(request).trim().split(",");
                            var point=new NavigationMap.Point(Integer.parseInt(xyz[0]),Integer.parseInt(xyz[2]),Integer.parseInt(xyz[1]));
                            if(maps.get(args[1]).surface(point,0)<0) throw new IllegalArgumentException("Invalid stage");
                            for(int id:walkers) {
                                world.despawn(id);
                                world.restore(id,args[1],new MovementState.Location(point,point,0));
                            }
                            Files.delete(request);
                        } catch(java.io.IOException e) { throw new java.io.UncheckedIOException(e); }
                    }
                    if(tick%5==0) for(int id:walkers) {
                        var actor=world.snapshot(id);
                        if(actor==null) continue;
                        var pos=actor.position();
                        System.out.println("POS "+tick+" "+id+" "+pos.x()+" "+pos.height()+" "+pos.y());
                    }
                    return;
                }
                if(targeting && clear==0 && Files.exists(Path.of("clear-target"))) clear=tick;
                if(!targeting && !auction && clear==0 && dispatcher.dashboardPlayers().size()==2*regions.size()) clear=tick+500;
                if(clear!=tick)return;
                for(var m:dispatcher.dashboardMonsters()){
                    String city=(String)m.get("region");
                    if(regions.contains(city))
                        dispatcher.monsterDied(city,(int)m.get("entity_id"),tick);
                }
                System.out.println("CLEARED "+tick);
            }
        });
        var socket=new GameWebSocketServer(new InetSocketAddress("127.0.0.1",Integer.parseInt(args[0])),
                new ConnectionRegistry(),dispatcher,new PacketDecoder(),new PacketEncoder());
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            try{socket.stop(1000);}catch(InterruptedException ignored){}
            loop.stop();dispatcher.shutdown();metrics.close();
        }));
        socket.startAndWait();loop.start();
        System.out.println("READY");
    }
}
