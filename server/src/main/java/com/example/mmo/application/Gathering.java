package com.example.mmo.application;

import com.example.mmo.game.MovementOwner;
import com.example.mmo.game.World;
import com.example.mmo.game.SpawnArea;
import com.example.mmo.game.navigation.NavigationMap.Point;
import com.google.gson.JsonObject;
import java.sql.SQLException;
import java.util.*;
import java.io.IOException;
import java.nio.file.*;
import com.google.gson.Gson;
import com.example.mmo.game.MonsterPopulation;
import com.example.mmo.game.GameLoop;
import static com.example.mmo.application.Battle.*;

/** Mutated only on the owning region's game loop. A handle identifies one life, never a site. */
final class Gathering {
    static final JsonObject CONFIG=InventoryService.read("../data/gathering.json");
    static final int HEALTH=value(CONFIG,"health");
    static final long RESPAWN=value(CONFIG,"respawn_seconds")*(long)GameLoop.TICKS_PER_SECOND;
    static final double REACH=1.85;
    private static int serial=10_000_000;
    final World world;
    final String region;
    final Random random;
    final List<Node> nodes=new ArrayList<>();
    record State(int id,String kind,int site,int hp,int worker,long start,long contact,int[] coords) {}
    static final class Node {
        final String kind;
        List<Point> sites;
        long cooldown=RESPAWN;
        int site=-1,id,hp,worker,areaId;
        long due,start,contact,next,tool;
        Node(String kind,List<Point> sites) { this.kind=kind;this.sites=sites; }
        Point point() { return sites.get(site); }
        void release() { worker=0; start=contact=tool=0; }
    }

    Gathering(World world,String region,Random random) {
        this.world=world; this.region=region; this.random=random;
        var config=CONFIG.getAsJsonObject("regions").getAsJsonObject(region);
        if(world.map(region)==null) return;
        var used=originalSites;
        for(var kind:KINDS) {
            var sites=new ArrayList<Point>();
            if(config!=null) for(var row:config.getAsJsonArray(kind)) {
                var a=row.getAsJsonArray();
                var point=new Point(a.get(0).getAsInt(),a.get(2).getAsInt(),a.get(1).getAsInt());
                if(world.map(region).surface(point,0)<0 || !used.add(point))
                    throw new IllegalArgumentException("Invalid "+region+" "+kind+" site "+point);
                sites.add(point);
            }
            int count=config==null?0:value(CONFIG,"active_per_kind");
            if(count>sites.size()) throw new IllegalArgumentException("Need enough sites for "+kind);
            defaults.put(kind,new Pool(List.copyOf(sites),new Settings(count,value(CONFIG,"respawn_seconds"))));
            for(int i=0;i<count;i++) nodes.add(new Node(kind,sites));
        }
        layout=defaults;
        respawn(0);
    }
    static final List<String> KINDS=List.of("wood","ore");
    record Settings(int count,int respawnSeconds) {}
    record Layout(String revision,Map<String,double[][]> sites,Map<String,Settings> settings,List<SpawnArea> areas) {
        Layout(String revision,Map<String,double[][]> sites,Map<String,Settings> settings) {
            this(revision,sites,settings,List.of());
        }
    }
    private List<SpawnArea> areas=List.of();
    record Allocation(String kind,int id,Pool pool) {}
    record Pool(List<Point> sites,Settings settings) {}
    private final Map<String,Pool> defaults=new LinkedHashMap<>();
    private final Set<Point> originalSites=new HashSet<>();
    private Map<String,Pool> layout;
    private final java.util.concurrent.atomic.AtomicReference<List<Allocation>> pending=
            new java.util.concurrent.atomic.AtomicReference<>();
    private String revision=UUID.randomUUID().toString(), previousFile;
    private Path file;
    private MonsterPopulation terrain;

    void enableEditor(Path directory,MonsterPopulation terrain) throws IOException {
        this.terrain=terrain;
        file=directory.resolve(region+"-resources.json");
        if(Files.exists(file)) {
            previousFile=Files.readString(file);
            var draft=new Gson().fromJson(previousFile,Layout.class);
            layout=validate(draft);
            nodes.clear();
            install(draft);
            respawn(0);
        }
    }

    // Two legacy Wetlands sites are closer to the arrival point than monster sites.
    boolean originalSite(Point p) {
        return originalSites.contains(p);
    }

    synchronized Map<String,Object> editorLayout() {
        var settings=new LinkedHashMap<String,Settings>();
        var sites=new ArrayList<MonsterPopulation.SpawnSite>();
        layout.forEach((kind,pool)->{
            settings.put(kind,pool.settings);
            for(var p:pool.sites) sites.add(new MonsterPopulation.SpawnSite(kind,p.x()/1000.,p.y()/1000.,p.height()/1000.));
        });
        return Map.of("revision",revision,"sites",sites,"areas",areas,"settings",settings,"paint",Map.of(),
                "maxCount",Map.of("wood",128,"ore",128));
    }

    private Map<String,Pool> validate(Layout draft) {
        if(draft==null || draft.sites==null || draft.settings==null ||
                !draft.sites.keySet().equals(defaults.keySet()) || !draft.settings.keySet().equals(defaults.keySet()))
            throw new IllegalArgumentException("Expected wood and ore.");
        var map=world.map(region);
        var polygons=SpawnArea.validate(draft.areas,defaults.keySet());
        var used=new ArrayList<Point>();
        var next=new LinkedHashMap<String,Pool>();
        for(String kind:KINDS) {
            var cfg=draft.settings.get(kind);
            var coords=draft.sites.get(kind);
            if(cfg==null || coords==null || cfg.count<0 || cfg.count>128 || cfg.respawnSeconds<1 ||
                    cfg.respawnSeconds>86400 || coords.length+used.size()>1024)
                throw new IllegalArgumentException("Invalid "+kind+" settings or too many sites.");
            if(coords.length<cfg.count)
                throw new IllegalArgumentException(kind+" needs a spawn point for each active resource.");
            var points=new ArrayList<Point>();
            for(var pair:coords) {
                if(pair==null || pair.length!=2 || !Double.isFinite(pair[0]+pair[1]) ||
                        Math.abs(pair[0])>500 || Math.abs(pair[1])>500)
                    throw new IllegalArgumentException("Invalid coordinates.");
                int cell=map.uniqueSurface(new Point((int)Math.round(pair[0]*1000),(int)Math.round(pair[1]*1000),0).horizontal());
                if(cell<0 || (!terrain.permitsSpawn(map.point(cell)) && !originalSite(map.point(cell)))) throw new IllegalArgumentException("Choose clear resource ground.");
                var p=map.point(cell);
                if(used.stream().anyMatch(q->distance(p,q)<=2)) throw new IllegalArgumentException("Keep resources over 2 m apart.");
                points.add(p);
                used.add(p);
            }
            SpawnArea.split(polygons,kind,points,cfg.count,128);
            next.put(kind,new Pool(List.copyOf(points),cfg));
        }
        return next;
    }

    synchronized Map<String,Object> saveLayout(Layout draft) throws IOException {
        if(draft==null || !revision.equals(draft.revision)) throw new IllegalArgumentException("Resources changed. Reload before saving.");
        var next=validate(draft);
        Files.createDirectories(file.getParent());
        if(!Objects.equals(previousFile,Files.exists(file)?Files.readString(file):null))
            throw new IllegalArgumentException("Resource file changed externally. Restart and reload.");
        var json=new Gson().toJson(draft);
        var tmp=Files.createTempFile(file.getParent(),"resources-", ".tmp");
        try {
            Files.writeString(tmp,json);
            Files.move(tmp,file,StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
        } finally { Files.deleteIfExists(tmp); }
        previousFile=json;
        layout=next;
        install(draft);
        revision=UUID.randomUUID().toString();
        return editorLayout();
    }

    private void install(Layout draft) {
        areas=draft.areas==null?List.of():List.copyOf(draft.areas);
        var allocations=new ArrayList<Allocation>();
        layout.forEach((kind,pool)->{
            for(var part:SpawnArea.split(areas,kind,pool.sites,pool.settings.count,128))
                allocations.add(new Allocation(kind,part.id(),new Pool(part.points(),
                        new Settings(part.count(),pool.settings.respawnSeconds))));
        });
        pending.set(allocations);
    }

    // Simulation thread only. Keep live handles, work and damage on retained points.
    private void applyLayout() {
        if(pending.get()==null) return;
        var next=pending.getAndSet(null);
        if(next==null) return;
        var updated=new ArrayList<Node>();
        for(var allocation:next) {
            var kind=allocation.kind;
            var pool=allocation.pool;
            var old=nodes.stream().filter(n->n.kind.equals(kind) && n.areaId==allocation.id)
                    .sorted(Comparator.comparingInt(n->n.worker!=0?0:n.hp>0?1:2)).toList();
            int left=pool.settings.count;
            for(var n:old) {
                int index=n.site<0?-1:pool.sites.indexOf(n.point());
                if(left==0 || (index<0 && n.hp>0)) {
                    n.release();
                    n.hp=0;
                    continue;
                }
                n.site=index;
                n.sites=pool.sites;
                n.cooldown=pool.settings.respawnSeconds*GameLoop.TICKS_PER_SECOND;
                updated.add(n);
                left--;
            }
            for(int i=0;i<left;i++) {
                var n=new Node(kind,pool.sites);
                n.areaId=allocation.id;
                n.cooldown=pool.settings.respawnSeconds*GameLoop.TICKS_PER_SECOND;
                updated.add(n);
            }
        }
        for(var n:nodes) if(!updated.contains(n)) { n.release(); n.hp=0; }
        nodes.clear();
        nodes.addAll(updated);
    }

    void respawn(long now) {
        applyLayout();
        for(var n:nodes) if(n.hp==0 && n.due<=now) {
            var free=new ArrayList<Integer>();
            for(int i=0;i<n.sites.size();i++) free.add(i);
            for(var other:nodes) if(other.hp>0 && other.areaId==n.areaId && other.kind.equals(n.kind)) free.remove(Integer.valueOf(other.site));
            if(free.isEmpty()) continue;
            if(free.size()>1) free.remove(Integer.valueOf(n.site));
            n.site=free.get(random.nextInt(free.size()));
            n.id=++serial;
            n.hp=HEALTH;
        }
    }
    List<State> snapshot() {
        var result=new ArrayList<State>();
        for(var n:nodes) if(n.hp>0) result.add(new State(n.id,n.kind,n.site,n.hp,n.worker,n.start,n.contact,
                new int[]{n.point().x(),n.point().height(),n.point().y()}));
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
            if(distance(battle.pos(h),n.point())>45 || (!close(h,n) && !world.approachResource(h.id,n.point(),battle.now))) {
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
            n.due=now+n.cooldown;
            b.cancel(h);
        }
        n.hp--;
    }
}
