package com.example.mmo.server;

import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.application.*;
import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.network.*;
import com.example.mmo.protocol.*;
import com.example.mmo.server.event.*;
import java.net.InetSocketAddress;
import java.nio.file.*;
import java.util.*;

/** Isolated loopback fixture. Move each pair into range only once both have joined. */
public final class BossVisualEncounter {
    public static void main(String[] args) throws Exception {
        var maps=new HashMap<String,NavigationMap>();
        for(var region:Regions.ALL) maps.put(region,NavigationMap.load(Path.of("maps",region+".nav")));
        var world=new World(maps);
        var metrics=new EventMetricsService();
        var loop=new GameLoop(new ServerEventContext(world,metrics));
        var store=new PlayerStore(Files.createTempDirectory(Path.of("build"),"visual-").resolve("mmo3d.sqlite"));
        var pairs=new HashMap<String,List<Integer>>();
        var regions=new HashMap<String,String>();
        for(String arg:args){
            var parts=arg.split(":");
            String region=parts[0], boss=parts[1];
            regions.put(boss,region);
            var map=world.map(region);
            for(int i=0;i<2;i++){
                int id=store.list(store.authenticate(boss+i,"arena_test",true)).getFirst().id();
                pairs.computeIfAbsent(boss,k->new ArrayList<>()).add(id);
                store.travel(id,"town",region,map.point(map.nearest(map.spawn(),750,500)));
                // Both players need to survive stray Sobioor mobs for three seal cycles.
                String weapon=i==0?"longsword":"great_bow";
                if(boss.equals("vorrakh"))
                    OssivarTest.equip(store,id,weapon,"ashen_oath_ring","stormglass_amulet");
                else OssivarTest.equip(store,id,weapon);
            }
        }
        var dispatcher=new MovementDispatcher(loop,world,store);
        loop.addTickListener(dispatcher);
        var ready=new HashMap<String,Long>();
        loop.addTickListener(tick->{
            if(tick%10!=0)return;
            for(var entry:pairs.entrySet()){
                var boss=entry.getKey();
                var team=entry.getValue();
                if(team.stream().anyMatch(id->world.snapshot(id)==null))continue;
                if(tick!=ready.computeIfAbsent(boss,k->tick+200))continue;
                var region=regions.get(boss);
                var map=world.map(region);
                var m=dispatcher.dashboardMonsters().stream().filter(row->region.equals(row.get("region")) && boss.equals(row.get("species"))).findFirst().orElseThrow();
                var point=new NavigationMap.Point((int)Math.round((double)m.get("x")*1000),(int)Math.round((double)m.get("z")*1000),(int)Math.round((double)m.get("height")*1000));
                for(int id:team){
                    int offset=id==team.getFirst()?1500:-1500;
                    int cell=map.nearest(new NavigationMap.Point(point.x()+offset,point.y(),point.height()),1000,800);
                    var p=cell<0 ? point : map.point(cell);
                    world.despawn(id);
                    world.restore(id,region,new MovementState.Location(p,p,0));
                }
                System.out.println("START "+boss+" "+tick);
            }
        });
        var socket=new GameWebSocketServer(new InetSocketAddress("127.0.0.1",Integer.getInteger("boss.port",18769)),new ConnectionRegistry(),dispatcher,new PacketDecoder(),new PacketEncoder());
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            try{socket.stop(1000);}catch(InterruptedException ignored){}
            loop.stop();dispatcher.shutdown();metrics.close();
        }));
        socket.startAndWait();metrics.start();loop.start();
    }
}
