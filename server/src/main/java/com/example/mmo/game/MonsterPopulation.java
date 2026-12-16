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
        final Pool pool;
        int id,target;
        long due,think,idle,hold;
        int retaliation;
        double reach=1.4;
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
        try {
            var json = new Gson().fromJson(Files.readString(Path.of("monsters.json")),com.google.gson.JsonObject.class);
            var populations=new HashMap<String,MonsterPopulation>();
            for (var entry:json.entrySet()) {
                var map=world.map(entry.getKey());
                if (map!=null) populations.put(entry.getKey(),new MonsterPopulation(map,
                        new Gson().fromJson(entry.getValue(),Group[].class),new Random()));
            }
            return populations;
        } catch(IOException e) { throw new UncheckedIOException(e); }
    }

    private static final Map<String,double[][]> AUTHORED=readSites();
    private static Map<String,double[][]> readSites() {
        try {
            var json=Files.readString(Path.of("../data/monster_sites.json"));
            return new Gson().fromJson(json,new com.google.gson.reflect.TypeToken<Map<String,double[][]>>() {});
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
        this.map=map;
        this.random=random;
        paths=new MovementPathfinder(map);
        nextId=Regions.code(map.region())*1000000;
        var ground=map.reachableGround();
        ground.removeIf(p->insideBazaar(p) || within(p,map.spawn(),8) || within(p,map.services().get(108),6));
        // Reserve authored territories first, then spread other groups reproducibly.
        Collections.shuffle(ground,new Random(map.region().hashCode()));
        Arrays.sort(groups,Comparator.comparing(g->g.center==null && !AUTHORED.containsKey(g.species)));
        var used=new ArrayList<Point>();
        for (var g:groups) {
            if (g.count<1 || g.wander<=0 || g.respawnSeconds<1 || g.aggro<0 || g.leash<g.wander)
                throw new IllegalArgumentException("Invalid group "+g);
            var sites=new ArrayList<Point>();
            var authored=AUTHORED.get(g.species);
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
        for(var slot:slots) spawn(slot,0);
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
            s.motion=null;
            s.due=tick+GameLoop.TICKS_PER_SECOND*(long)s.pool.group.respawnSeconds;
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

    public void attackRange(int id,double reach) {
        for(var slot:slots) if(slot.id==id) { slot.reach=reach; return; }
    }

    public void control(int id,long until,int speed) {
        for(var s:slots) if(s.id==id && s.motion!=null) {
            s.hold=until;
            s.motion.speedPercent=speed;
        }
    }

    public boolean push(int id,Point source,long tick) {
        for(var s:slots) if(s.id==id && s.motion!=null) {
            boolean moved=s.motion.push(map,source,tick,this::insideBazaar);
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

    private boolean route(Slot s,Point goal,double limit,long tick) {
        var path=paths.findPath(map.surface(s.motion.anchor(),0),map.nearest(goal,750,500),2500);
        if(path.isEmpty() || path.stream().anyMatch(p->insideBazaar(p) || !within(p,s.home,limit))) return false;
        s.motion.startMovingAlong(MovementOwner.MONSTER_AI,path,tick);
        return true;
    }

    public void advance(long tick,List<World.Snapshot> players) {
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
                decide(s,tick,players);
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
        if(!s.returning && (g.aggro>0 || s.retaliation!=0)) for(var p:players) {
            if(!map.region().equals(p.region()) || insideBazaar(p.position()) || !within(p.position(),s.home,g.leash)) continue;
            if(p.id()==quarry) { chosen=p; break; }
            if(within(here,p.position(),g.aggro) &&
                    (chosen==null || distance(here,p.position())<distance(here,chosen.position()))) chosen=p;
        }
        if(chosen!=null) {
            if(within(here,chosen.position(),s.reach)
                    && World.clearSegment(map,s.motion.anchor(),chosen.position())) {
                s.motion.stopMoving(tick);
                s.target=(int)chosen.id();
                return;
            }
            boolean close=within(here,chosen.position(),1.4);
            if(route(s,chosen.position(),g.leash,tick)) {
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
            route(s,s.home,g.leash,tick);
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
