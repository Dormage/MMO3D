package com.example.mmo.application;

import com.example.mmo.game.World;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import java.nio.file.*;
import java.util.Map;
import static com.example.mmo.application.BattleTest.check;

public final class PvpTest {
    static Battle.Hero join(Battle b, PlayerStore store, String name) throws Exception {
        int id=store.list(store.authenticate(name,"sample",true)).getFirst().id();
        b.world.spawn(id,b.region);
        var hero=new Battle.Hero(id,new InventoryService(id,b.world,store));
        hero.name=name;
        var bag=new InventoryService.Bag();
        bag.slots.put("main_hand",bag.mint("loop_staff",1,1));
        hero.bag.install(bag);
        hero.equip(0);
        b.heroes.put(id,hero);
        return hero;
    }
    public static void main(String[] args) throws Exception {
        for(String region:new String[]{"town","graveyard"}) {
            Path dir=Files.createTempDirectory(Path.of("build"),"pvp-");
            Path db=dir.resolve("test.sqlite");
            try {
                var store=new PlayerStore(db);
                var map=NavigationMap.load(Path.of("maps",region+".nav"));
                var b=new Battle(new World(Map.of(region,map)),region,null);
                var a=join(b,store,"Ember");
                var v=join(b,store,"Torch");
                var third=join(b,store,"Watcher");
                var court=new Battle(b.world,"arena",null);
                court.heroes.put(a.id,a);
                court.heroes.put(v.id,v);
                var mark=new Battle.Effect();
                mark.count=3; mark.tier=4; mark.end=720;
                v.disruption.put(a.id,mark);
                check(court.visible(v,third).get("disrupt")==mark && !b.visible(v,third).containsKey("disrupt"),
                        "Arena observer sees the fighter's marks only in court");
                v.disruption.clear();
                a.target=-v.id;
                court.settleArena(500);
                court.step(600);
                check(a.target==0 && a.cast==null && v.hp==v.max,"No combat during result display");
                b.now=500;
                b.inspect(a,-a.id);
                check(a.inspected==0,"Self selection");
                b.inspect(a,-v.id);
                b.turn(a);
                var frame=b.frame(a);
                check(frame.inspected()==-v.id && frame.heroes().get(v.id).name().equals("Torch")
                        && a.target==0 && a.cast==null && v.hp==v.max,"Passive inspection");
                check(frame.pvp()==region.equals("graveyard"),"Zone flag");
                if(!frame.pvp()) {
                    b.select(a,-v.id);
                    b.duelHit(a,v,100,true);
                    check(!b.use(a,1) && a.target==0 && v.hp==v.max,"Safe attack or skill");
                    continue;
                }
                a.party=v.party=new Social.Party();
                b.duelHit(a,v,100,true);
                check(v.hp==v.max && !b.use(a,1) && !b.hostile(a,v),"Friendly fire");
                check(!b.frame(a).heroes().get(v.id).hostile(),"Party targeting");
                v.party=null;
                check(b.frame(a).heroes().get(v.id).hostile(),"Enemy targeting");
                b.inspect(a,-v.id);
                b.inspect(a,Integer.MAX_VALUE);
                check(!b.useOn(a,1,Integer.MAX_VALUE) && !b.useOn(a,1,0) && a.cast==null
                        && a.inspected==-v.id,"Rejected retarget must not cast on previous player");
                check(b.useOn(a,1,-v.id),"Selected skill");
                b.now=a.cast.end();
                b.turn(a);
                check(v.hp<v.max && b.frame(third).heroes().get(v.id).hp()==v.hp,"PvP impact");
                check(a.combat(b.now)==2 && v.combat(b.now)==1 && v.combat(b.now+1000)==0,"Passive combat timer");
                check(a.combat(b.now+1499)==2 && a.combat(b.now+1500)==0,"Active combat timer");
                b.duelHit(v,a,1,true);
                check(a.combat(b.now)==2 && v.combat(b.now)==2 && b.frame(a).foes().contains(-v.id),"Retaliation");
                b.apply(v,"burn",1,2,5,a.id,500);
                int before=v.hp;
                b.now+=100;
                b.effects(v);
                check(v.hp<before,"PvP burn");
                before=v.hp;
                b.heroes.remove(a.id);
                b.now+=100;
                b.effects(v);
                check(v.hp==before && b.victim(a,-v.id)==null,"Damage across regions");
                b.heroes.put(a.id,a);
                b.select(third,-v.id);
                check(third.target==-v.id,"Third attacker");
                b.duelHit(a,v,v.max*2,true);
                check(v.hp==0 && a.target==0 && third.target==0 && v.revive>b.now,"PvP defeat");
                b.now=v.revive;
                b.turn(v);
                check(v.hp==v.max,"PvP revival");
                b.challenge(a,v.id);
                b.answer(v,a.id,true);
                b.select(third,-v.id);
                check(a.active() && third.target==0,"Duel isolation");
            } finally {
                Files.deleteIfExists(db);
                Files.delete(dir);
            }
        }
        System.out.println("Passive targeting, safe zone, open PvP, death, respawn and duel isolation passed");
    }
}
