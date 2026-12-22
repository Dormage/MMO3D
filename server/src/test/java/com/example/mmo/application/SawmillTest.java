package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import java.nio.file.*;
import java.util.*;
import static com.example.mmo.application.BattleTest.check;
import static com.example.mmo.application.GatheringTest.state;

public final class SawmillTest {
    static InventoryService.Bag seed(String raw) {
        var d=new InventoryService.Bag();
        d.gold=25;
        d.slots.put("0",d.mint(raw,1,3));
        return d;
    }
    static String command(String action,int station,long rev) {
        return "{\"action\":\""+action+"\",\"station\":"+station+",\"rev\":"+rev+",\"count\":999,\"tier\":6}";
    }
    public static void main(String[] args) throws Exception {
        test("mill_wood","wood_log",109,2101,0);
        test("smelt_ore","ore",112,2201,0);
        test("refine_essence","knowledge_essence",115,2301,0);
    }

    static void test(String action,String raw,int first,int base,int price) throws Exception {
        var dir=Files.createTempDirectory(Path.of("build"),"mill-");
        Path db=dir.resolve("test.sqlite");
        try {
            var store=new PlayerStore(db);
            int id=store.list(store.authenticate("Miller","sample",true)).getFirst().id();
            var map=NavigationMap.load(Path.of("maps/town.nav"));
            var world=new World(Map.of("town",map));
            world.spawn(id,"town");
            store.inventory(id,InventoryService.JSON.toJson(seed(raw)));
            var inv=new InventoryService(id,world,store);
            check(!inv.request(command(action,first,0)).isEmpty(),"Out of range");
            for(int station=first;station<first+3;station++) {
                var point=map.point(map.nearest(map.services().get(station),2300,400));
                world.despawn(id);
                world.restore(id,"town",new MovementState.Location(point,point,0));
                var full=seed(raw);
                for(int slot=1;slot<InventoryService.BAG;slot++) full.slots.put(""+slot,full.mint("mace",1,1));
                inv.install(full);
                check(!inv.request(command(action,station,0)).isEmpty() && state(inv).gold==25 &&
                        state(inv).slots.get("0").count()==3,"Full bag rollback");
                inv.install(seed(raw));
                for(double roll:new double[]{0,.0149,.015,.03,.12,.34,.51,.99}) {
                    var d=seed(raw);
                    inv.refine(d,action,station,10000,new Random(){
                        @Override public double nextDouble(){ return roll; }
                    });
                    var odds=new double[][]{{70,45,25,12,5,1.5},{53,48,31,16,7,2.5},{34,51,38,22,10,4}};
                    for(int i=0;i<6;i++) {
                        int n=roll*100<odds[station-first][i]?(i==0?2:1):0;
                        check((first==115?d.essenceYield:first==109?d.millYield:d.metalYield)[i]==n,"Mill probability");
                        int tier=i+1;
                        check(d.slots.values().stream().filter(it->it.tier()==tier && it.definition()==base+tier)
                                .mapToInt(InventoryService.Item::count).sum()==n,"Incorrect material or quantity");
                    }
                }
            }
            check(!inv.request(command(action,102,0)).isEmpty(),"Wrong service");
            check(!inv.request(command(first==109?"smelt_ore":"mill_wood",first+2,0)).isEmpty(),"Mismatched recipe");
            check(inv.request(command(action,first+2,0)).isEmpty(),"Refine");
            check(!inv.request(command(action,first+2,0)).isEmpty(),"Stale request");
            var saved=new InventoryService(id,world,store);
            var result=state(saved);
            check(result.rev==1 && result.gold==25-price && result.slots.get("0").count()==2 &&
                    Arrays.equals(result.essenceYield,state(inv).essenceYield) && Arrays.equals(result.metalYield,state(inv).metalYield) && Arrays.equals(result.millYield,state(inv).millYield) && result.slots.equals(state(inv).slots),"Relog");
            check(!saved.request(command(action,first+2,1)).isEmpty(),"Cooldown bypass");
            if (raw.equals("knowledge_essence")) {
                var point=map.point(map.nearest(map.services().get(first+2),2300,400));
                saved.defeat("cinder_eye",point,point);
                check(saved.nearby().size()==1,"Expected a single essence drop");
                check(saved.request(command("pickup_nearby",0,2)).isEmpty(),"Collect monster essence");
                check(state(saved).slots.get("0").count()==3 && state(saved).gold==30-price,"Essence and gold pickup");
            }
            System.out.println(action+": six grades, three levels, range, rollback, persistence and cooldown passed");
        } finally {
            Files.deleteIfExists(db);
            Files.delete(dir);
        }
    }
}
