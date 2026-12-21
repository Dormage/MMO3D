package com.example.mmo.game.navigation;

import com.example.mmo.game.WorldCoord;
import com.example.mmo.game.WorldPosition;

import java.io.*;
import java.nio.file.*;
import java.util.*;

/** Immutable server geography. Horizontal X/Y are Godot X/Z. Height is Godot Y.
 * All positions are in thousandths of a gameplay unit (one metre for these maps).
 * A surface id is valid only for this particular bake. */
public final class NavigationMap {
    public record Point(WorldPosition horizontal, int height) {
        public Point(int x, int y, int height) { this(new WorldPosition(x,y), height); }
        public int x() { return horizontal.x(); }
        public int y() { return horizontal.y(); }
    }

    private static final int MAGIC = 0x4e415631;
    private static final int STEP = WorldCoord.TILE_SCALE / 2;
    private static final int[] DX = {1,-1,0,0};
    private static final int[] DY = {0,0,1,-1};
    private final String region;
    private final Point spawn;
    private final Map<Integer,Point> services;
    private final int[] x, y, height, edges, head, next;
    private final int left, bottom, width, rows;

    public static NavigationMap load(Path file) throws IOException {
        try (var in = new DataInputStream(new BufferedInputStream(Files.newInputStream(file)))) {
            return new NavigationMap(in);
        }
    }

    private static void require(boolean valid) throws IOException {
        if (!valid) throw new IOException("Invalid navigation map");
    }

    private static Point readPoint(DataInputStream in) throws IOException {
        return new Point(in.readInt(), in.readInt(), in.readInt());
    }

    private NavigationMap(DataInputStream in) throws IOException {
        require(in.readInt()==MAGIC);
        int length = in.readInt();
        require(length>0 && length<=64);
        region = new String(in.readNBytes(length), java.nio.charset.StandardCharsets.US_ASCII);
        require(region.matches("[a-z0-9_]+") && in.readInt()==STEP);
        spawn = readPoint(in);
        int count = in.readInt();
        require(count>=0 && count<=1024);
        var anchors = new TreeMap<Integer,Point>();
        for (int i=0; i<count; i++) require(anchors.put(in.readInt(),readPoint(in))==null);
        services = Collections.unmodifiableMap(anchors);
        int n = in.readInt();
        require(n>0 && n<=1_000_000);
        x = new int[n];
        y = new int[n];
        height = new int[n];
        edges = new int[4*n];
        int minX=Integer.MAX_VALUE, minY=Integer.MAX_VALUE;
        int maxX=Integer.MIN_VALUE, maxY=Integer.MIN_VALUE;
        for (int i=0; i<n; i++) {
            x[i]=in.readInt();
            y[i]=in.readInt();
            height[i]=in.readInt();
            require(Math.abs((long)x[i])<=100000 && Math.abs((long)y[i])<=100000
                    && Math.abs((long)height[i])<=10000000);
            minX=Math.min(minX,x[i]);
            minY=Math.min(minY,y[i]);
            maxX=Math.max(maxX,x[i]);
            maxY=Math.max(maxY,y[i]);
            for (int d=0; d<4; d++) edges[4*i+d]=in.readInt();
        }
        left=minX;
        bottom=minY;
        width=maxX-left+1;
        rows=maxY-bottom+1;
        require((long)width*rows<=4_000_000);
        head=new int[width*rows];
        Arrays.fill(head,-1);
        next=new int[n];
        for (int i=0; i<n; i++) {
            int cell=(y[i]-bottom)*width+x[i]-left;
            next[i]=head[cell];
            int layers=0;
            for (int j=next[i]; j!=-1; j=next[j]) {
                require(height[i]!=height[j] && ++layers<32);
            }
            head[cell]=i;
            for (int d=0; d<4; d++) {
                int j=edges[4*i+d];
                if (j==-1) continue;
                require(j>=0 && j<n && x[j]==x[i]+DX[d] && y[j]==y[i]+DY[d]
                        && Math.abs(height[i]-height[j])<=500 && edges[4*j+(d^1)]==i);
            }
        }
        // Godot stitch links can span unsupported ground. Never infer walkability
        // from their endpoints. Only sampled, contiguous edges authorize steps.
        int links=in.readInt();
        require(links>=0 && links<=4096);
        for (int i=0; i<links; i++) {
            readPoint(in);
            readPoint(in);
            require(in.readUnsignedByte()<=1);
        }
        require(in.read()==-1 && nearest(spawn,750,500)>=0);
    }

    public String region() { return region; }
    public Point spawn() { return spawn; }
    public Map<Integer,Point> services() { return services; }
    public int size() { return height.length; }
    public Point point(int id) { return new Point(x[id]*STEP+STEP/2,y[id]*STEP+STEP/2,height[id]); }
    int column(int id) { return x[id]; }
    int row(int id) { return y[id]; }

    /** Exact horizontal cell. Reject ambiguous floors instead of guessing. */
    public int surface(Point p, int tolerance) {
        int first = first(Math.floorDiv(p.x(),STEP), Math.floorDiv(p.y(),STEP));
        int result=-1;
        for (int i=first; i>=0; i=next[i]) {
            if (Math.abs((long)height[i]-p.height())>tolerance) continue;
            if (result!=-1) return -1;
            result=i;
        }
        return result;
    }

    /** A horizontal request alone cannot select between stacked floors. */
    public int uniqueSurface(WorldPosition p) {
        int id = first(Math.floorDiv(p.x(), STEP), Math.floorDiv(p.y(), STEP));
        return id >= 0 && next[id] < 0 ? id : -1;
    }

    /** Allow island clicks at the eroded grass edge to land on an adjacent
     * cell. Keep stacked floors ambiguous and leave reachability to A*. */
    public int clickSurface(WorldPosition p) {
        int cx=Math.floorDiv(p.x(),STEP), cy=Math.floorDiv(p.y(),STEP);
        int exact=first(cx,cy);
        if(exact>=0 || !region.equals("island")) return uniqueSurface(p);
        long best=700L*700;
        int goal=-1;
        for(int x=cx-1;x<=cx+1;x++) for(int y=cy-1;y<=cy+1;y++) {
            int id=first(x,y);
            if(id<0 || next[id]>=0) continue;
            long d=p.distanceSquared(point(id).horizontal());
            if(d<=best) {
                best=d;
                goal=id;
            }
        }
        return goal;
    }

    // A terrain pick near an eroded edge can fall just outside the walk grid.
    // Only project empty cells. Never choose between overlapping floors.
    public int terrainClick(Point p) {
        int cx=Math.floorDiv(p.x(),STEP), cy=Math.floorDiv(p.y(),STEP);
        if(first(cx,cy)>=0) return uniqueSurface(p.horizontal());
        int candidate=nearest(p,700,600);
        if(candidate<0) return -1;
        return uniqueSurface(point(candidate).horizontal());
    }

    private int first(int cx,int cy) {
        if (cx<left || cy<bottom || cx>=left+width || cy>=bottom+rows) return -1;
        return head[(cy-bottom)*width+cx-left];
    }

    /** Bounded projection for known spawn/interaction anchors. Never use as a
     * substitute for validating a path from the entity's current surface. */
    public int nearest(Point p,int radius,int tolerance) {
        if (radius<0 || radius>5000 || tolerance<0) throw new IllegalArgumentException();
        int cx=Math.floorDiv(p.x(),STEP), cy=Math.floorDiv(p.y(),STEP);
        int r=radius/STEP+1, result=-1;
        long best=Long.MAX_VALUE;
        for (int u=cx-r; u<=cx+r; u++) {
            for (int v=cy-r; v<=cy+r; v++) {
                for (int i=first(u,v); i>=0; i=next[i]) {
                    long dh=(long)height[i]-p.height();
                    if (Math.abs(dh)>tolerance) continue;
                    long dist=p.horizontal().distanceSquared(point(i).horizontal());
                    if (dist<=(long)radius*radius && dist+dh*dh<best) {
                        best=dist+dh*dh;
                        result=i;
                    }
                }
            }
        }
        return result;
    }

    public record Portal(Point position, Point approach) {}

    /** Find a clickable surface on the spawn side of walls and narrow gaps.
     * The town NPC is solid and fixed. A spectral guide can move onto the reachable floor. */
    public Portal portal() {
        Point marker = services.get(108);
        int start = nearest(spawn,750,500);
        if (marker == null || start < 0) return null;
        var seen = new BitSet(size());
        var queue = new ArrayDeque<Integer>();
        queue.add(start);
        seen.set(start);
        Point best = null;
        long distance = Long.MAX_VALUE;
        // Gates are local to spawn. Never project to another floor or across the biome.
        while (!queue.isEmpty()) {
            int index = queue.removeFirst();
            Point p = point(index);
            if (p.horizontal().distanceSquared(spawn.horizontal()) > 15000L*15000) continue;
            long rise = (long)p.height()-marker.height();
            long score = p.horizontal().distanceSquared(marker.horizontal()) + rise*rise;
            if (score < distance && Math.abs(rise)<=500 && uniqueSurface(p.horizontal()) == index) {
                best = p;
                distance = score;
            }
            for (int d=0; d<4; d++) {
                int next = neighbor(index,d);
                if (next >= 0 && !seen.get(next)) {
                    queue.add(next);
                    seen.set(next);
                }
            }
        }
        // A blocked gate is a map error. Only adjust the walk target, never the NPC.
        return best != null && distance <= 2300L*2300 ? new Portal(marker,best) : null;
    }

    // Diagonals require both orthogonal routes to end on the SAME layer.
    int neighbor(int id,int direction) {
        if (direction<4) return edges[4*id+direction];
        int a=(direction-4)/2, b=2+(direction&1);
        int u=edges[4*id+a], v=edges[4*id+b];
        if (u<0 || v<0) return -1;
        int dest=edges[4*u+b];
        return dest>=0 && dest==edges[4*v+a] && Math.abs(height[dest]-height[id])<=500 ? dest : -1;
    }

    /** Only cells in the player's connected component qualify for spawn pools. */
    public List<Point> reachableGround() { return connectedGround(true); }

    public int cellMillimetres() { return STEP; }

    /** Include narrow paths and every reachable bridge level for the map inspector. */
    public List<Point> walkableSurfaces() { return connectedGround(false); }

    private List<Point> connectedGround(boolean requireSpawnClearance) {
        int start = nearest(spawn,750,500);
        var cells = new ArrayList<Point>();
        var seen = new BitSet(size());
        var queue = new ArrayDeque<Integer>();
        queue.add(start);
        seen.set(start);
        while (!queue.isEmpty()) {
            int id = queue.removeFirst();
            Point p = point(id);
            boolean clear = true;
            for (int d=0; d<4; d++) {
                int next = neighbor(id,d);
                if (next < 0) clear = false;
                else if (!seen.get(next)) {
                    queue.add(next);
                    seen.set(next);
                }
            }
            if (!requireSpawnClearance || (clear && uniqueSurface(p.horizontal()) == id)) cells.add(p);
        }
        return cells;
    }

    public boolean canStep(int from,int to) {
        if (from<0 || from>=size() || to<0 || to>=size()) return false;
        for (int d=0; d<8; d++) if (neighbor(from,d)==to) return true;
        return false;
    }
}
