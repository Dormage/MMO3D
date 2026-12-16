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

/** Loopback only. Position two idle witnesses beside each live role in turn. */
public final class RoadEncounter {
    public static void main(String[] args) throws Exception {
        var maps=new HashMap<String,NavigationMap>();
        for(var region:Regions.ALL) maps.put(region,NavigationMap.load(Path.of("maps",region+".nav")));
        var world=new World(maps);
        boolean harvest=Arrays.asList(args).contains("--gather");
        boolean court=Arrays.asList(args).contains("--court");
        boolean debt=Arrays.asList(args).contains("--debt");
        boolean king=Arrays.asList(args).contains("--king");
        boolean sky=Arrays.asList(args).contains("--sky");
        boolean desert=Arrays.asList(args).contains("--desert");
        String region=desert || king?"desert":court?"wetlands":(harvest || sky)?"island":"ruins2";
        var map=world.map(region);
        var metrics=new EventMetricsService();
        var loop=new GameLoop(new ServerEventContext(world,metrics));
        var store=new PlayerStore(Files.createTempDirectory(Path.of("build"),"road-live-").resolve("mmo3d.sqlite"));
        for(int i=0;i<2;i++){
            int id=store.list(store.authenticate("road_player"+i,"arena_test",true)).getFirst().id();
            if(court || king || debt) {
                var point=map.reachableGround().stream().min(Comparator.comparingDouble(
                    p->debt?Math.hypot(p.x()+34000,p.y()-88000):king?Math.hypot(p.x()-70750,p.y()-3250):Math.hypot(p.x()-82750,p.y()+57750))).orElseThrow();
                store.travel(id,"town",region,point);
                com.example.mmo.application.OssivarTest.equip(store,id,i==0?"longsword":"great_bow");
            } else store.travel(id,"town",region,map.point(map.nearest(map.spawn(),750,500)));
        }
        var dispatcher=new MovementDispatcher(loop,world,store);
        loop.addTickListener(dispatcher);
        boolean beasts=Arrays.asList(args).contains("--beasts");
        var roles=desert?List.of("sun_scarab","opal_cobra","sirocco","glass_stinger","maw_of_dust"):
                sky?List.of("cloudhart","vesper_owl","spire_drake","tideclaw","aurora_ray"):
                beasts?List.of("giltwatch","gloomfang"):List.of("road_breaker","road_bowyer","road_hexer","road_knife","road_warden");
        if(!harvest && !court && !king && !debt) loop.addTickListener(new TickListener(){
            long start;
            public void onTick(long tick){
                var team=dispatcher.dashboardPlayers();
                if(team.size()!=2){start=0;return;}
                if(start==0)start=tick;
                long dt=tick-start;
                int visit=sky || desert?210:330;
                if(dt<200 || (dt-200)%visit!=0)return;
                int phase=(int)((dt-200)/visit);
                int clearPhase=roles.size()+(desert?1:0);
                if(phase>clearPhase)return;
                var mobs=dispatcher.dashboardMonsters().stream().filter(m->m.get("region").equals(region)).toList();
                if(phase==clearPhase){
                    for(var m:mobs)dispatcher.monsterDied(region,(int)m.get("entity_id"),tick);
                    System.out.println("Pack cleared "+tick);
                    return;
                }
                if(desert && phase==roles.size()){
                    // Retreat both witnesses while the last pack is still pursuing.
                    var gate=map.point(map.nearest(map.spawn(),750,500));
                    for(var hero:team){
                        int id=(int)hero.get("character_id");
                        world.despawn(id);
                        world.restore(id,region,new MovementState.Location(gate,gate,0));
                    }
                    System.out.println("Bazaar retreat "+tick);
                    return;
                }
                var m=mobs.stream().filter(row->roles.get(phase).equals(row.get("species"))).findFirst().orElseThrow();
                var point=new NavigationMap.Point((int)Math.round((double)m.get("x")*1000),(int)Math.round((double)m.get("z")*1000),(int)Math.round((double)m.get("height")*1000));
                var p=map.point(map.nearest(point,1000,750));
                int gap=sky || desert?750:beasts?(phase==0?5500:3300):phase==1 || phase==2 ? 4500 : 1000;
                for(int sign:List.of(1,-1)){
                    int cell=map.nearest(new NavigationMap.Point(p.x()+sign*gap,p.y(),p.height()),750,800);
                    if(cell>=0 && world.clear(region,p,map.point(cell))){p=map.point(cell);break;}
                }
                for(var hero:team){
                    int id=(int)hero.get("character_id");
                    world.despawn(id);
                    world.restore(id,region,new MovementState.Location(p,p,0));
                }
                System.out.println("Visit "+m+" tick "+tick);
            }
        });
        var socket=new GameWebSocketServer(new InetSocketAddress("127.0.0.1",18764),new ConnectionRegistry(),dispatcher,new PacketDecoder(),new PacketEncoder());
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            try{socket.stop(1000);}catch(InterruptedException ignored){}
            loop.stop();dispatcher.shutdown();metrics.close();
        }));
        socket.startAndWait();metrics.start();loop.start();
    }
}
