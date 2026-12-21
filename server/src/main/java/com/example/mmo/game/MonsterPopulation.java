package com.example.mmo.game;

import com.example.mmo.game.navigation.*;
import com.example.mmo.game.navigation.NavigationMap.Point;
import com.google.gson.Gson;
import java.io.*;
import java.nio.file.*;
import java.util.*;

/** Owned by the simulation thread. Neither spawn coordinates nor targets come from clients. */
public final class MonsterPopulation {
    record Group(String species,int count,double wander,double aggro,double leash,int respawnSeconds,double[] center) {}
    record Pool(Group group,List<Point> sites) {}
    public record View(int id,String species,Point position,int target) {}
    private static final class Slot {
        Pool pool;
        int areaId;
        int id,target;
        long due,think,idle,hold;
        int retaliation;
        double reach=1.4;
        int radius=400;
        Slot nextNearby;
        Point home;
        MovementState motion;
        boolean returning;
        Slot(Pool pool) { this.pool=pool; }
    }
    private final NavigationMap map;
    private final MovementPathfinder paths;
    private final Random random;
    private final List<Slot> slots=new ArrayList<>();
    private int nextId;

    public static Map<String,MonsterPopulation> load(World world) {
        return load(world,null);
    }

    public static Map<String,MonsterPopulation> load(World world,Path directory) {
        try {
            var json = new Gson().fromJson(Files.readString(Path.of("monsters.json")),com.google.gson.JsonObject.class);
            var populations=new HashMap<String,MonsterPopulation>();
            var catalog=new LinkedHashMap<String,Group>();
            for (var entry:json.entrySet()) {
                var groups=new Gson().fromJson(entry.getValue(),Group[].class);
                for(var group:groups) catalog.putIfAbsent(group.species,group);
                var map=world.map(entry.getKey());
                if(map!=null && (directory!=null || Arrays.stream(groups).anyMatch(g->g.count>0))) populations.put(entry.getKey(),new MonsterPopulation(map,groups,new Random()));
            }
            if(directory!=null) {
                if(world.map("town")!=null && !populations.containsKey("town"))
                    populations.putIfAbsent("town",new MonsterPopulation(world.map("town"),new Group[0],new Random()));
                for(var entry:populations.entrySet()) {
                    var population=entry.getValue();
                    population.expandCatalog(catalog);
                    population.enableEditor(directory.resolve(entry.getKey()+".json"));
                }
            }
            return populations;
        } catch(IOException e) { throw new UncheckedIOException(e); }
    }

    private static final Set<String> PASSIVE = Set.of("bee","bear","bear_cub","piglet","mole","elephant_calf","mama_elephant","papa_elephant","duck","lamb","deer","peacock","wolf");
    private final Set<String> nativeSpecies=new LinkedHashSet<>();

    private void expandCatalog(Map<String,Group> catalog) {
        for(var g:catalog.values()) {
            if(defaults.putIfAbsent(g.species,g)!=null) continue;
            var disabled=new Group(g.species,0,g.wander,g.aggro,g.leash,g.respawnSeconds,null);
            layout.put(g.species,new Pool(disabled,List.of()));
        }
    }

    private final Path siteFile;
    private final Map<String,double[][]> authoredSites;
    private final BitSet placementGround=new BitSet();
    private String revision=UUID.randomUUID().toString();
    private Map<String,double[][]> readSites() {
        try {
            var json=Files.readString(siteFile);
            return new Gson().fromJson(json,new com.google.gson.reflect.TypeToken<LinkedHashMap<String,double[][]>>() {});
        } catch(IOException e) { throw new UncheckedIOException(e); }
    }

    private static long distance(Point a,Point b) {
        long h=(long)a.height()-b.height();
        return a.horizontal().distanceSquared(b.horizontal())+h*h;
    }
    private static boolean within(Point a,Point b,double metres) {
        return distance(a,b)<=metres*metres*1e6;
    }
    private static Point center(Group g) {
        return new Point((int)(g.center[0]*1000),(int)(g.center[2]*1000),(int)(g.center[1]*1000));
    }

    MonsterPopulation(NavigationMap map,Group[] groups,Random random) {
        this(map,groups,random,Path.of("../data/monster_sites.json"));
    }

    MonsterPopulation(NavigationMap map,Group[] groups,Random random,Path siteFile) {
        this.siteFile=siteFile;
        this.map=map;
        authoredSites=readSites();
        this.random=random;
        paths=new MovementPathfinder(map);
        nextId=Regions.code(map.region())*1000000;
        var ground=map.reachableGround();
        ground.removeIf(p->insideBazaar(p) || within(p,map.spawn(),8) || within(p,map.services().get(108),6));
        for(var p:ground) placementGround.set(map.surface(p,0));
        // Reserve authored territories first, then spread other groups reproducibly.
        Collections.shuffle(ground,new Random(map.region().hashCode()));
        Arrays.sort(groups,Comparator.comparing(g->g.center==null && !authoredSites.containsKey(g.species)));
        var used=new ArrayList<Point>();
        for (var g:groups) {
            // Native editor choices with no authored sites. Never auto-place them.
            if (g.count==0 && PASSIVE.contains(g.species)) {
                nativeSpecies.add(g.species);
                expandCatalog(Map.of(g.species,g));
                continue;
            }
            if (g.count<1 || g.wander<=0 || g.respawnSeconds<1 || g.aggro<0 || g.leash<g.wander)
                throw new IllegalArgumentException("Invalid group "+g);
            var sites=new ArrayList<Point>();
            var authored=authoredSites.get(g.species);
            if(authored!=null) {
                for(var xz:authored) {
                    var requested=new Point((int)Math.round(xz[0]*1000),(int)Math.round(xz[1]*1000),0);
                    int cell=map.uniqueSurface(requested.horizontal());
                    if(cell<0 || !ground.contains(map.point(cell)) || used.stream().anyMatch(q->within(map.point(cell),q,2)))
                        throw new IllegalArgumentException("Invalid "+g.species+" site "+requested);
                    sites.add(map.point(cell));
                    used.add(map.point(cell));
                }
            } else {
                Point origin=g.center!=null ? center(g) : ground.stream()
                        .filter(p->used.stream().noneMatch(q->within(p,q,5))).findFirst().orElseThrow();
                var candidates=new ArrayList<Point>();
                for (var p:ground) if (within(origin,p,g.count>1?9:4)) candidates.add(p);
                candidates.sort(Comparator.comparingLong(p->distance(p,origin)));
                for (var p:candidates) {
                    if (used.stream().anyMatch(q->within(p,q,2))) continue;
                    sites.add(p);
                    used.add(p);
                    if (sites.size()==g.count*2+1) break;
                }
            }
            if (sites.size()<=g.count) throw new IllegalArgumentException("Insufficient sites "+map.region()+" "+g.species);
            nativeSpecies.add(g.species);
            defaults.put(g.species,g);
            layout.put(g.species,new Pool(g,List.copyOf(sites)));
            var paint=authoredSites.get("_paint_"+g.species);
            if(paint!=null) territories.put(g.species,paint);
            // Each consecutive six sites belong to one den, including on respawn.
            if(g.species.equals("gloomfang")) {
                if(g.count%4!=0 || sites.size()!=g.count/4*6)
                    throw new IllegalArgumentException("Expected six sites per four hounds");
                for(int j=0;j<sites.size();j+=6) {
                    var den=new Pool(g,List.copyOf(sites.subList(j,j+6)));
                    for(int i=0;i<4;i++) slots.add(new Slot(den));
                }
                continue;
            }
            var pool=new Pool(g,List.copyOf(sites));
            for(int i=0;i<g.count;i++) slots.add(new Slot(pool));
        }
        for(var slot:slots) {
            if(brood(slot)) slot.due=Long.MAX_VALUE;
            else spawn(slot,0);
        }
    }

    public record SpawnSite(String species,double x,double z,double height) {}
    public record Settings(int count,double aggro,double wander,int respawnSeconds) {}
    public record Layout(String revision,Map<String,double[][]> sites,Map<String,double[][]> paint,
                         Map<String,Settings> settings,List<SpawnArea> areas) {
        public Layout(String revision,Map<String,double[][]> sites,Map<String,double[][]> paint,Map<String,Settings> settings) {
            this(revision,sites,paint,settings,List.of());
        }
    }
    private List<SpawnArea> areas=List.of();
    private record Allocation(int id,Pool pool) {}
    private final Map<String,Group> defaults=new LinkedHashMap<>();
    private Map<String,Pool> layout=new LinkedHashMap<>();
    private final Map<String,double[][]> territories=new TreeMap<>();
    private final java.util.concurrent.atomic.AtomicReference<List<Allocation>> pending=
            new java.util.concurrent.atomic.AtomicReference<>();
    private Path override;
    private String previousFile;

    void enableEditor(Path file) throws IOException {
        override=file;
        if(!Files.exists(file)) return;
        previousFile=Files.readString(file);
        var draft=new Gson().fromJson(previousFile,Layout.class);
        // Older files only contain the original biome (or the old town subset).
        if(draft!=null && draft.settings!=null && draft.sites!=null) {
            for(var g:defaults.values()) {
                if((nativeSpecies.contains(g.species) && g.count>0) || draft.settings.containsKey(g.species) ||
                        draft.sites.containsKey(g.species)) continue;
                draft.settings.put(g.species,new Settings(0,g.aggro,g.wander,g.respawnSeconds));
                draft.sites.put(g.species,new double[0][]);
            }
        }
        install(draft,validate(draft));
        slots.clear();
        applyLayout();
        for(var slot:slots) if(!brood(slot)) spawn(slot,0);
    }

    public synchronized List<SpawnSite> spawnSites() {
        var sites=new ArrayList<SpawnSite>();
        for(var pool:layout.values()) for(var p:pool.sites)
            sites.add(new SpawnSite(pool.group.species,p.x()/1000.,p.y()/1000.,p.height()/1000.));
        return sites;
    }

    public boolean permitsSpawn(Point p) {
        int id=map.surface(p,0);
        return id>=0 && placementGround.get(id) && (!map.region().equals("dragon_lair") || inLairChamber(p));
    }

    public synchronized Map<String,Object> editorLayout() {
        var settings=new TreeMap<String,Settings>();
        var leash=new TreeMap<String,Double>();
        var maximum=new TreeMap<String,Integer>();
        for(var pool:layout.values()) {
            var g=pool.group;
            settings.put(g.species,new Settings(g.count,g.aggro,g.wander,g.respawnSeconds));
            leash.put(g.species,g.leash);
            maximum.put(g.species,defaults.get(g.species).count==1?1:128);
        }
        return Map.of("revision",revision,"sites",spawnSites(),"areas",areas,"paint",Map.copyOf(territories),
                "settings",settings,"leash",leash,"maxCount",maximum,"nativeSpecies",List.copyOf(nativeSpecies),"passiveSpecies",List.copyOf(PASSIVE));
    }

    private Map<String,Pool> validate(Layout draft) {
        var names=defaults.keySet();
        if(draft==null || draft.sites==null || draft.paint==null || draft.settings==null ||
                !names.containsAll(draft.sites.keySet()) || !names.equals(draft.settings.keySet()) ||
                !names.containsAll(draft.paint.keySet())) throw new IllegalArgumentException("Invalid species list.");
        var next=new LinkedHashMap<String,Pool>();
        var used=new ArrayList<Point>();
        var polygons=SpawnArea.validate(draft.areas,names);
        int total=polygons.stream().mapToInt(SpawnArea::count).sum();
        for(String name:names) {
            var base=defaults.get(name);
            var cfg=draft.settings.get(name);
            var coords=draft.sites.getOrDefault(name,new double[0][]);
            if(cfg==null || coords==null || cfg.count<0 || cfg.count>128 || cfg.aggro<0 ||
                    cfg.aggro>base.leash || cfg.wander<0 || cfg.wander>base.leash ||
                    !Double.isFinite(cfg.aggro+cfg.wander) || cfg.respawnSeconds<1 || cfg.respawnSeconds>86400)
                throw new IllegalArgumentException("Invalid settings for "+name);
            if(PASSIVE.contains(name) && cfg.aggro!=0)
                throw new IllegalArgumentException(name+" only retaliates. Aggro must be zero.");
            if(base.count==1 && cfg.count>1) throw new IllegalArgumentException("Only one "+name+" per encounter.");
            if(coords.length<cfg.count)
                throw new IllegalArgumentException(name+" needs a spawn point for each active monster.");
            total+=cfg.count;
            if(total>512 || used.size()+coords.length>1024) throw new IllegalArgumentException("Limit per map is 512 actors and 1024 sites.");
            var g=new Group(name,cfg.count,cfg.wander,cfg.aggro,base.leash,cfg.respawnSeconds,base.center);
            var circles=draft.paint.getOrDefault(name,new double[0][]);
            if(circles==null || circles.length>200) throw new IllegalArgumentException("Limit painting to 200 stamps per species.");
            for(var c:circles)
                if(c==null || c.length!=3 || !Double.isFinite(c[0]+c[1]+c[2]) || Math.abs(c[0])>500 ||
                        Math.abs(c[1])>500 || c[2]<1 || c[2]>30) throw new IllegalArgumentException("Invalid brush.");
            var points=new ArrayList<Point>();
            for(var pair:coords) {
                if(pair==null || pair.length!=2 || !Double.isFinite(pair[0]+pair[1]) ||
                        Math.abs(pair[0])>500 || Math.abs(pair[1])>500) throw new IllegalArgumentException("Invalid coordinates.");
                int cell=map.uniqueSurface(new Point((int)Math.round(pair[0]*1000),(int)Math.round(pair[1]*1000),0).horizontal());
                if(cell<0 || !permitsSpawn(map.point(cell))) throw new IllegalArgumentException(name+" needs clear spawn ground.");
                var p=map.point(cell);
                pair[0]=p.x()/1000.; pair[1]=p.y()/1000.;
                if(used.stream().anyMatch(q->within(p,q,2))) throw new IllegalArgumentException(name+" needs more than 2 m spacing.");
                used.add(p);
                points.add(p);
            }
            var split=SpawnArea.split(polygons,name,points,cfg.count,base.count==1?1:128);
            for(var p:split.getFirst().points())
                if(circles.length>0 && Arrays.stream(circles).noneMatch(c->Math.hypot(p.x()/1000.-c[0],p.y()/1000.-c[1])<=c[2]))
                    throw new IllegalArgumentException(name+" is outside its territory.");
            next.put(name,new Pool(g,List.copyOf(points)));
        }
        return next;
    }

    public synchronized Map<String,Object> saveLayout(Layout draft) throws IOException {
        if(draft==null || !revision.equals(draft.revision)) throw new IllegalArgumentException("Map changed. Reload before saving.");
        var next=validate(draft);
        Files.createDirectories(override.getParent());
        if(!Objects.equals(previousFile,Files.exists(override)?Files.readString(override):null))
            throw new IllegalArgumentException("Layout changed externally. Restart and reload.");
        var json=new Gson().toJson(draft);
        var tmp=Files.createTempFile(override.getParent(),"layout-", ".tmp");
        try {
            Files.writeString(tmp,json);
            Files.move(tmp,override,StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
        } finally { Files.deleteIfExists(tmp); }
        previousFile=json;
        install(draft,next);
        return editorLayout();
    }

    private void install(Layout draft,Map<String,Pool> next) {
        layout=next;
        territories.clear();
        territories.putAll(draft.paint);
        areas=draft.areas==null?List.of():List.copyOf(draft.areas);
        var allocations=new ArrayList<Allocation>();
        for(var pool:next.values()) {
            var g=pool.group;
            for(var part:SpawnArea.split(areas,g.species,pool.sites,g.count,128)) {
                if(part.count()==0) continue;
                var group=new Group(g.species,part.count(),g.wander,g.aggro,g.leash,g.respawnSeconds,g.center);
                allocations.add(new Allocation(part.id(),new Pool(group,part.points())));
            }
        }
        pending.set(allocations);
        revision=UUID.randomUUID().toString();
    }

    // Only the simulation thread changes slots. Keep survivors' IDs, homes and cooldowns.
    private void applyLayout() {
        var next=pending.getAndSet(null);
        if(next==null) return;
        var updated=new ArrayList<Slot>();
        for(var allocation:next) {
            var pool=allocation.pool;
            var g=pool.group;
            var old=new ArrayList<Slot>();
            for(var slot:slots) if(slot.areaId==allocation.id && slot.pool.group.species.equals(g.species)) old.add(slot);
            if(old.size()>g.count && !g.species.equals("gloomfang"))
                old.sort(Comparator.comparingInt(s->s.motion==null?2:s.target==0?1:0));
            int packs=g.species.equals("gloomfang")?(g.count+3)/4:1;
            int index=0;
            for(int i=0;i<packs;i++) {
                int n=Math.min(g.count-index,packs==1?g.count:4);
                // Split surplus sites across dens, keeping the authored order.
                int extra=pool.sites.size()-g.count;
                int start=index+i*extra/packs;
                var den=packs==1?pool:new Pool(g,pool.sites.subList(start,index+n+(i+1)*extra/packs));
                for(int j=0;j<n;j++,index++) {
                    var s=index<old.size()?old.get(index):new Slot(den);
                    s.areaId=allocation.id;
                    s.pool=den;
                    if(s.areaId!=0 && s.motion!=null && !den.sites.contains(s.home)) {
                        s.motion=null;
                        s.due=0;
                    }
                    if(brood(s) && s.motion==null) s.due=Long.MAX_VALUE;
                    updated.add(s);
                }
            }
        }
        slots.clear();
        slots.addAll(updated);
    }

    private boolean awakened;
    private boolean brood(Slot s) {
        return map.region().equals("dragon_lair") && s.pool.group.species.startsWith("black_dragon_brood_");
    }
    public void summonBrood(long tick) {
        for(var s:slots) if(brood(s) && s.motion==null) spawn(s,tick);
    }
    public void dismissBrood() {
        for(var s:slots) if(brood(s)) {
            s.motion=null;
            s.due=Long.MAX_VALUE;
        }
    }
    public boolean awakened() { return awakened; }
    // Inner face of the portal room in build_dragon_lair.py, in millimetres.
    public static boolean inLairChamber(Point p) { return p.y()<34936; }

    // Once pulled, crossing back through the doorway gives no protection.
    private void updateLair(long tick,List<World.Snapshot> players) {
        if(players.isEmpty() && awakened) {
            awakened=false;
            for(var s:slots) if(s.motion!=null) {
                s.hold=s.think=0;
                s.target=s.retaliation=0;
                s.returning=true;
                s.motion.stopMoving(tick);
            }
        }
        if(!awakened && (players.stream().anyMatch(p->inLairChamber(p.position()))
                || slots.stream().anyMatch(s->s.motion!=null && s.retaliation!=0))) {
            awakened=true;
            for(var s:slots) { s.think=0; s.returning=false; }
        }
    }

    private void spawn(Slot slot,long tick) {
        var free=new ArrayList<>(slot.pool.sites);
        for (var other:slots) if(other.motion!=null)
            free.removeIf(p->p.equals(other.home) || within(p,other.motion.position(),1));
        if(free.isEmpty()) { slot.due=tick+100; return; }
        if(free.size()>1) free.remove(slot.home);
        slot.home=free.get(random.nextInt(free.size()));
        slot.motion=new MovementState(slot.home,slot.pool.group.species.equals("gloomfang")?4:2);
        slot.id=++nextId;
        slot.target=slot.retaliation=0;
        slot.hold=0;
        slot.returning=false;
        slot.idle=tick+random.nextInt(50,300);
        slot.think=tick+random.nextInt(20);
    }

    /** Future server death event hook. No client command may invoke this. */
    public boolean died(int id,long tick) {
        for(var s:slots) if(s.motion!=null && s.id==id) {
            if(s.pool.group.species.equals("black_dragon")) dismissBrood();
            s.motion=null;
            s.due=brood(s)?Long.MAX_VALUE:tick+GameLoop.TICKS_PER_SECOND*(long)s.pool.group.respawnSeconds;
            return true;
        }
        return false;
    }

    public void retaliate(int id,int attacker) {
        for(var s:slots) if(s.id==id && s.motion!=null && s.target==0) {
            s.retaliation=s.target=attacker;
            s.returning=false;
            s.think=0;
        }
    }

    public void body(int id,double reach,double radius) {
        for(var slot:slots) if(slot.id==id) {
            slot.reach=reach+radius;
            slot.radius=(int)Math.round(1000*radius);
            return;
        }
    }

    // Intrusive buckets avoid per-tick allocations and all-pairs scans. Each
    // slot is indexed at tick start, but checked against its current position.
    private final Slot[] nearby=new Slot[1024];
    private static final int BUCKET=8000;
    private static int bucket(int x,int y) { return (x*73+y*151)&1023; }

    private void indexBodies() {
        Arrays.fill(nearby,null);
        for(var s:slots) if(s.motion!=null) {
            var p=s.motion.position();
            int key=bucket(Math.floorDiv(p.x(),BUCKET),Math.floorDiv(p.y(),BUCKET));
            s.nextNearby=nearby[key];
            nearby[key]=s;
        }
    }

    private boolean obstructed(Slot s,Point step) {
        Point here=s.motion.position();
        int x=Math.floorDiv(step.x(),BUCKET),y=Math.floorDiv(step.y(),BUCKET);
        for(int i=x-1;i<=x+1;i++) for(int j=y-1;j<=y+1;j++) {
            for(Slot other=nearby[bucket(i,j)];other!=null;other=other.nextNearby) {
                if(other==s) continue;
                Point p=other.motion.position();
                long gap=s.radius+other.radius+100L;
                // Always allow bodies already touching to move apart.
                long next=distance(step,p);
                if(next<gap*gap && next<distance(here,p)) return true;
            }
        }
        return false;
    }

    // Only spend a second path search when another body actually blocks the
    // next step. A clear firing position is enough, even if the prey is surrounded.
    private void detour(Slot s,long tick) {
        var motion=s.motion;
        var goal=motion.goal();
        Group g=s.pool.group;
        double limit=s.target!=0 || s.returning ? 2*g.leash : g.wander;
        var path=paths.findPath(map.surface(motion.anchor(),0),map.surface(goal,0),1200,
                p->forbidden(s,p) || !within(p,s.home,limit) || obstructed(s,p),
                p->s.target!=0 && within(p,goal,s.reach) && World.clearSegment(map,p,goal));
        if(path.isEmpty()) motion.stopMoving(tick);
        else motion.startMovingAlong(MovementOwner.MONSTER_AI,path,tick);
        s.think=tick+30;
    }

    public void control(int id,long until,int speed) {
        for(var s:slots) if(s.id==id && s.motion!=null) {
            s.hold=until;
            s.motion.speedPercent=speed;
        }
    }

    public boolean push(int id,Point source,long tick) {
        for(var s:slots) if(s.id==id && s.motion!=null) {
            boolean moved=s.motion.push(map,source,tick,p->forbidden(s,p));
            s.think=tick+30;
            return moved;
        }
        return false;
    }

    public List<View> snapshot() {
        var views=new ArrayList<View>();
        for(var s:slots) if(s.motion!=null)
            views.add(new View(s.id,s.pool.group.species,s.motion.position(),s.target));
        return views;
    }

    // Rampart footprint including gate approaches, in navigation millimetres.
    private boolean insideBazaar(Point p) {
        return map.region().equals("desert") && Math.abs(p.x())<=52250
                && p.y()>=-52250 && p.y()<=55250;
    }

    private boolean forbidden(Slot s,Point p) {
        return insideBazaar(p) || (map.region().equals("ruins2") && s.pool.group.species.startsWith("road_")
                && p.x()>=-73000 && p.x()<=81000 && p.y()>=-84000 && p.y()<=34000);
    }

    private boolean route(Slot s,Point goal,double limit,long tick) {
        var path=paths.findPath(map.surface(s.motion.anchor(),0),map.nearest(goal,750,500),map.region().equals("dragon_lair")?map.size()*4:2500);
        if(path.isEmpty() || path.stream().anyMatch(p->forbidden(s,p) || !within(p,s.home,limit))) return false;
        s.motion.startMovingAlong(MovementOwner.MONSTER_AI,path,tick);
        return true;
    }

    public void advance(long tick,List<World.Snapshot> players) {
        applyLayout();
        boolean lair=map.region().equals("dragon_lair");
        if(lair) updateLair(tick,players);
        indexBodies();
        for(var s:slots) {
            if(s.motion==null) {
                if(tick>=s.due) spawn(s,tick);
                continue;
            }
            if(s.motion.getOwner()==MovementOwner.FORCED) {
                MovementAdvancer.advance(s.motion,tick);
                continue;
            }
            if(tick<s.hold) continue;
            if(tick>=s.think) {
                s.think=tick+30;
                decide(s,tick,lair && !awakened ? List.of() : players);
            }
            if(s.motion.isMoving() && obstructed(s,s.motion.nextStep())) {
                detour(s,tick);
                if(!s.motion.isMoving() || obstructed(s,s.motion.nextStep())) continue;
            }
            if(s.motion.isMoving() && MovementAdvancer.advance(s.motion,tick).arrived())
                s.idle=tick+random.nextInt(120,450);
        }
    }

    private void decide(Slot s,long tick,List<World.Snapshot> players) {
        Group g=s.pool.group;
        Point here=s.motion.position();
        if(s.returning && here.equals(s.home)) s.returning=false;
        World.Snapshot chosen=null;
        boolean hound=g.species.equals("gloomfang");
        int quarry=s.target;
        if(hound && quarry==0) for(var mate:slots) {
            if(mate.pool==s.pool && mate.motion!=null && mate.target!=0) {
                quarry=mate.target;
                break;
            }
        }
        if((!s.returning || awakened) && (g.aggro>0 || s.retaliation!=0)) for(var p:players) {
            if(!map.region().equals(p.region()) || forbidden(s,p.position()) || !within(p.position(),s.home,p.id()==quarry ? 2*g.leash : g.leash)) continue;
            if(p.id()==quarry) { chosen=p; break; }
            if(g.aggro>0 && within(here,p.position(),g.aggro) &&
                    (chosen==null || distance(here,p.position())<distance(here,chosen.position()))) chosen=p;
        }
        if(chosen!=null) {
            s.returning=false;
            if(within(here,chosen.position(),s.reach)
                    && World.clearSegment(map,s.motion.anchor(),chosen.position())) {
                s.motion.stopMoving(tick);
                s.target=(int)chosen.id();
                return;
            }
            boolean close=within(here,chosen.position(),1.4);
            if(route(s,chosen.position(),2*g.leash,tick)) {
                if(close) s.motion.stopMoving(tick);
                s.target=(int)chosen.id();
                return;
            }
        }
        if(s.target!=0) {
            s.target=s.retaliation=0;
            s.returning=true;
            s.motion.stopMoving(tick);
        }
        if(s.motion.isMoving()) return;
        if(s.returning) {
            route(s,s.home,2*g.leash,tick);
        } else if(tick>=s.idle) {
            s.idle=tick+100;
            int r=(int)(g.wander*1000);
            for(int i=0;i<8;i++) {
                var p=new Point(s.home.x()+random.nextInt(-r,r+1),s.home.y()+random.nextInt(-r,r+1),s.home.height());
                if(within(p,s.home,g.wander) && !within(p,here,1) && route(s,p,g.wander,tick)) break;
            }
        }
    }
}
