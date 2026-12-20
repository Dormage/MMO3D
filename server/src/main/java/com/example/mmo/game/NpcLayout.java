package com.example.mmo.game;

import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.game.navigation.NavigationMap.Point;
import com.google.gson.*;
import java.io.IOException;
import java.nio.file.*;
import java.util.*;

/** One versioned NPC layer per region. Service numbers are protocol IDs, never row indices. */
public final class NpcLayout {
    public record Row(int id,String key,double x,double z,double height,double yaw) {
        Point point() { return new Point(mm(x),mm(z),mm(height)); }
    }
    public record Draft(String revision,List<Row> sites) {}
    private record Version(Draft draft,Map<Integer,Point> services,Map<Integer,Point> actors,String packet) {}
    private static final Gson JSON=new Gson();
    private static final String[] NAMES={"Town Trader","Crafting Bench","Banker","Auctioneer","Newbie Guide","Hunter","Blacksmith",
            "Teleporter","Sawmill I","Sawmill II","Sawmill III","Smelter I","Smelter II","Smelter III",
            "Essence Refiner I","Essence Refiner II","Essence Refiner III","Varric · Arena Manager"};
    private static final double[] ANGLES={1.15,Math.PI/2,Math.PI,-1.02,.87,2.,Math.PI/2,0,Math.PI,Math.PI,Math.PI,
            Math.PI/2,Math.PI/2,Math.PI/2,-Math.PI/2,-Math.PI/2,-Math.PI/2,-Math.PI/2};
    private final Map<String,String> catalog=new TreeMap<>();
    private final Map<Integer,Row> defaults=new LinkedHashMap<>();
    private final NavigationMap map;
    private final Path file;
    private final BitSet connected=new BitSet();
    private volatile Version version;
    private String previous;

    public NpcLayout(NavigationMap map,Path directory) throws IOException {
        this.map=map;
        file=directory.resolve(map.region()+"-npcs.json");
        for(var p:map.walkableSurfaces()) connected.set(map.surface(p,0));
        var roster=JsonParser.parseString(Files.readString(Path.of("../data/townsfolk.json"))).getAsJsonObject();
        roster.entrySet().forEach(e->{
            var data=e.getValue().getAsJsonObject();
            catalog.put(e.getKey(),data.get("name").getAsString()+" · "+data.get("role").getAsString());
        });
        for(int i=0;i<NAMES.length;i++) {
            int id=101+i;
            if(id==108) continue; // Gates are part of the travel graph.
            catalog.put("service_"+id,id==101 && map.region().equals("ruins2")?"Marra Ninekeys · Black Market":NAMES[i]);
            var p=map.services().get(id);
            if(id==101 && map.region().equals("ruins2")) p=new Point(4000,-21000,2450);
            if(p!=null) defaults.put(id,new Row(id,"service_"+id,p.x()/1000.,p.y()/1000.,p.height()/1000.,id==101 && map.region().equals("ruins2")?0:Math.toDegrees(ANGLES[i])));
        }
        var posts=JsonParser.parseString(Files.readString(Path.of("npc_posts.json"))).getAsJsonObject();
        if(posts.has(map.region())) for(var r:JSON.fromJson(posts.get(map.region()),Row[].class)) defaults.put(r.id,r);
        List<Row> rows=List.copyOf(defaults.values());
        if(Files.exists(file)) {
            previous=Files.readString(file);
            rows=validate(JSON.fromJson(previous,Row[].class));
        }
        version=build(rows);
    }

    private static int mm(double n) { return (int)Math.round(n*1000); }
    // Prefer a clear spot in front of the actor, still inside the 2.45 m service radius.
    private Point approach(Row r) {
        var p=r.point();
        for(int offset:new int[]{0,45,-45,90,-90,135,-135,180}) {
            double angle=Math.toRadians(r.yaw+offset);
            var goal=new Point(p.x()+mm(1.65*Math.sin(angle)),p.y()+mm(1.65*Math.cos(angle)),p.height());
            int cell=map.nearest(goal,550,450);
            if(cell>=0 && connected.get(cell) && map.uniqueSurface(map.point(cell).horizontal())==cell)
                return map.point(cell);
        }
        int cell=map.nearest(p,2100,750);
        return cell<0?p:map.point(cell);
    }

    private Version build(List<Row> rows) {
        var services=new HashMap<Integer,Point>();
        var placed=new HashMap<Integer,Point>();
        var actors=new ArrayList<Object>();
        for(var r:rows) {
            var p=r.point();
            if(r.id<1000) services.put(r.id,p);
            placed.put(r.id,p);
            var target=approach(r);
            actors.add(Map.of("id",r.id,"key",r.key,"pos",new int[]{p.x(),p.height(),p.y()},
                    "yaw",mm(r.yaw),"approach",new int[]{target.x(),target.height(),target.y()}));
        }
        return new Version(new Draft(UUID.randomUUID().toString(),rows),Map.copyOf(services),Map.copyOf(placed),
                JSON.toJson(Map.of("region",map.region(),"actors",actors)));
    }

    private List<Row> validate(Row[] rows) {
        if(rows==null || rows.length>160) throw new IllegalArgumentException("Limit per region is 160 NPCs.");
        var ids=new HashSet<Integer>();
        var out=new ArrayList<Row>();
        for(var r:rows) {
            if(r==null || r.key==null || !catalog.containsKey(r.key) || !ids.add(r.id) ||
                    (r.key.startsWith("service_")?!r.key.equals("service_"+r.id):r.id<1000))
                throw new IllegalArgumentException("Invalid or duplicate NPC identity.");
            if(!Double.isFinite(r.x+r.z+r.height+r.yaw) || Math.abs(r.x)>500 || Math.abs(r.z)>500 ||
                    Math.abs(r.height)>500 || Math.abs(r.yaw)>360) throw new IllegalArgumentException("Invalid NPC transform.");
            var original=defaults.get(r.id);
            var p=r.point();
            if(original==null || !original.key.equals(r.key) || !original.point().equals(p)) {
                int cell=map.surface(p,0);
                if(cell<0 || !connected.get(cell) || !map.point(cell).equals(p) || map.uniqueSurface(p.horizontal())!=cell)
                    throw new IllegalArgumentException("Place NPCs on unambiguous walkable ground.");
            }
            for(var q:out) if(p.horizontal().distanceSquared(q.point().horizontal())<1000000 && Math.abs(p.height()-q.point().height())<2000)
                throw new IllegalArgumentException("Keep NPCs at least 1 m apart.");
            out.add(r);
        }
        return List.copyOf(out);
    }

    public Point service(int id) { return version.services.get(id); }
    public Point actor(int id) { return version.actors.get(id); }
    public List<Row> rows() { return version.draft.sites; }
    public String label(int id) {
        for (var row : version.draft.sites) if (row.id == id) return catalog.getOrDefault(row.key, row.key);
        return "NPC " + id;
    }
    public String packet() { return version.packet; }
    public Map<String,Object> editor() {
        var draft=version.draft;
        return Map.of("revision",draft.revision,"sites",draft.sites,"catalog",catalog);
    }
    public synchronized Map<String,Object> save(Draft draft) throws IOException {
        if(draft==null || !version.draft.revision.equals(draft.revision))
            throw new IllegalArgumentException("NPCs changed. Reload the map.");
        if(draft.sites==null) throw new IllegalArgumentException("Missing NPCs.");
        var next=build(validate(draft.sites.toArray(Row[]::new)));
        Files.createDirectories(file.getParent());
        if(!Objects.equals(previous,Files.exists(file)?Files.readString(file):null))
            throw new IllegalArgumentException("NPC file changed externally. Restart and reload.");
        var json=JSON.toJson(next.draft.sites);
        var tmp=Files.createTempFile(file.getParent(),"npcs-", ".tmp");
        try {
            Files.writeString(tmp,json);
            Files.move(tmp,file,StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
        } finally { Files.deleteIfExists(tmp); }
        previous=json;
        version=next;
        return editor();
    }
}
