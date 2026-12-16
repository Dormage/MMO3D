package com.example.mmo.application;

import com.example.mmo.game.MovementOwner;
import com.example.mmo.game.World;
import com.example.mmo.game.navigation.NavigationMap.Point;
import com.google.gson.JsonObject;
import java.sql.SQLException;
import java.util.*;
import static com.example.mmo.application.Battle.*;

/** Mutated only on the owning region's game loop. A handle identifies one life, never a site. */
final class Gathering {
    static final JsonObject CONFIG=InventoryService.read("../data/gathering.json");
    static final int HEALTH=value(CONFIG,"health");
    static final long RESPAWN=value(CONFIG,"respawn_seconds")*100L;
    static final double REACH=1.85;
    private static int serial=10_000_000;
    final World world;
    final String region;
    final Random random;
    final List<Node> nodes=new ArrayList<>();
    record State(int id,String kind,int site,int hp,int worker,long start,long contact) {}
    static final class Node {
        final String kind;
        final List<Point> sites;
        int site=-1,id,hp,worker;
        long due,start,contact,next,tool;
        Node(String kind,List<Point> sites) { this.kind=kind;this.sites=sites; }
        Point point() { return sites.get(site); }
        void release() { worker=0; start=contact=tool=0; }
    }

    Gathering(World world,String region,Random random) {
        this.world=world; this.region=region; this.random=random;
        var config=CONFIG.getAsJsonObject("regions").getAsJsonObject(region);
        if(config==null || world.map(region)==null) return;
        var used=new HashSet<Point>();
        for(var kind:List.of("wood","ore")) {
            var sites=new ArrayList<Point>();
            for(var row:config.getAsJsonArray(kind)) {
                var a=row.getAsJsonArray();
                var point=new Point(a.get(0).getAsInt(),a.get(2).getAsInt(),a.get(1).getAsInt());
                if(world.map(region).surface(point,0)<0 || !used.add(point))
                    throw new IllegalArgumentException("Invalid "+region+" "+kind+" site "+point);
                sites.add(point);
            }
            int count=value(CONFIG,"active_per_kind");
            if(count>=sites.size()) throw new IllegalArgumentException("Need spare sites for "+kind);
            for(int i=0;i<count;i++) nodes.add(new Node(kind,sites));
        }
        respawn(0);
    }
    void respawn(long now) {
        for(var n:nodes) if(n.hp==0 && n.due<=now) {
            var free=new ArrayList<Integer>();
            for(int i=0;i<n.sites.size();i++) if(i!=n.site) free.add(i);
            for(var other:nodes) if(other.hp>0 && other.kind.equals(n.kind)) free.remove(Integer.valueOf(other.site));
            n.site=free.get(random.nextInt(free.size()));
            n.id=++serial;
            n.hp=HEALTH;
        }
    }
    List<State> snapshot() {
        var result=new ArrayList<State>();
        for(var n:nodes) if(n.hp>0) result.add(new State(n.id,n.kind,n.site,n.hp,n.worker,n.start,n.contact));
        return result;
    }
    static boolean matches(Node n,InventoryService.Item tool) {
        return tool!=null && tool.key().equals(n.kind.equals("ore")?"pickaxe":"woodcutting_axe");
    }
    boolean close(Hero h,Node n) {
        return distance(world.snapshot(h.id).position(),n.point())<=REACH &&
                world.clear(region,world.anchor(h.id),n.point());
    }
    void request(Battle battle,Hero h,int id) {
        if(h.hp<=0 || h.controlled() || h.rooted() || h.cast!=null || h.active() ||
                world.snapshot(h.id).owner()==MovementOwner.FORCED) return;
        if(h.work!=null && h.work.id==id) return;
        battle.cancel(h);
        if(id==0) return;
        for(var n:nodes) if(n.id==id && n.hp>0) {
            var tool=h.bag.equipment().get("main_hand");
            if(!matches(n,tool)) {
                h.message=n.kind.equals("ore")?"Equip a pickaxe":"Equip a woodcutting axe";
                return;
            }
            if(n.worker!=0) { h.message="Already being gathered"; return; }
            if(distance(battle.pos(h),n.point())>45 || (!close(h,n) && !world.chase(h.id,n.point(),battle.now))) {
                h.message="Resource out of reach"; return;
            }
            h.work=n;
            h.workId=id;
            h.take("stealth");
            return;
        }
        h.message="Resource depleted";
    }

    void advance(Battle b,Hero h) {
        var n=h.work;
        var tool=h.bag.equipment().get("main_hand");
        long now=b.now;
        if(h.hp<=0 || h.controlled() || h.rooted() || h.active() || h.cast!=null ||
                n.hp==0 || n.id!=h.workId || !matches(n,tool) || (n.worker!=0 && n.worker!=h.id)
                || (n.tool!=0 && tool.uid()!=n.tool) || world.snapshot(h.id).owner()==MovementOwner.FORCED) {
            b.cancel(h); return;
        }
        if(!close(h,n)) {
            if(n.worker!=0 || !world.snapshot(h.id).moving()) b.cancel(h);
            return;
        }
        if(n.worker==0) {
            world.stop(h.id,now);
            n.worker=h.id;
            n.tool=tool.uid();
        }
        var stats=Hero.gear(tool).getAsJsonObject("stats");
        if(now>=n.next && n.contact==0) {
            long interval=Math.clamp(value(stats,"gather_speed_ms"),400,5000)/10;
            n.start=now;
            n.contact=now+interval*3/5;
            n.next=now+interval;
        }
        if(n.contact==0 || now<n.contact) return;
        n.contact=0;
        if(n.hp==1) {
            int amount=random.nextInt(1,3+Math.clamp(value(stats,"gather_power"),1,96));
            try {
                h.bag.gather(n.kind.equals("ore")?"ore":"wood_log",amount,n.point());
            } catch(SQLException | IllegalArgumentException error) {
                h.message="Could not save the drop. Try again.";
                b.cancel(h);
                return;
            }
            h.loot=true;
            h.message=(n.kind.equals("ore")?"Iron ore":"Wood logs")+" ×"+amount+" dropped";
            n.due=now+RESPAWN;
            b.cancel(h);
        }
        n.hp--;
    }
}
