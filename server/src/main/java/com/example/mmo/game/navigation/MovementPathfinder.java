package com.example.mmo.game.navigation;

import java.util.*;
import java.util.function.Predicate;
import com.example.mmo.game.navigation.NavigationMap.Point;

/** Adapted from the MMO server's octile A*. One reusable workspace per game loop.
 * Returns both endpoints. An empty route means invalid, unreachable or over budget. */
public final class MovementPathfinder {
    private final NavigationMap map;
    private final int[] cost, previous, seen;
    private final byte[] penalty;
    private int generation;

    private record Node(int id,int cost,int heuristic) {
        int score() { return cost+heuristic; }
    }

    private final PriorityQueue<Node> open = new PriorityQueue<>(
            Comparator.comparingInt(Node::score).thenComparingInt(Node::heuristic)
                    .thenComparingInt(Node::id));

    public MovementPathfinder(NavigationMap map) {
        this.map=map;
        cost=new int[map.size()];
        previous=new int[map.size()];
        seen=new int[map.size()];
        // Give the controller room to turn at posts and on bridge approaches.
        penalty=new byte[map.size()];
        for (int i=0; i<map.size(); i++) {
            for (int d=0; d<8; d++) {
                if (map.neighbor(i,d)<0) penalty[i]+=2;
            }
        }
    }

    private int octile(int a,int b) {
        int dx=Math.abs(map.column(a)-map.column(b));
        int dy=Math.abs(map.row(a)-map.row(b));
        return 10*Math.max(dx,dy)+4*Math.min(dx,dy);
    }

    public List<Point> findPath(int start,int destination,int budget) {
        return findPath(start,destination,budget,null,null);
    }

    public List<Point> findPath(int start,int destination,int budget,
                                Predicate<Point> blocked,Predicate<Point> inRange) {
        if (start<0 || destination<0 || start>=map.size() || destination>=map.size() || budget<1)
            return List.of();
        if (++generation==0) {
            Arrays.fill(seen,0);
            generation=1;
        }
        open.clear();
        cost[start]=0;
        previous[start]=-1;
        seen[start]=generation;
        open.add(new Node(start,0,octile(start,destination)));
        while (!open.isEmpty() && budget-->0) {
            Node node=open.remove();
            int id=node.id();
            if (cost[id]!=node.cost()) continue;
            if (id==destination || (id!=start && inRange!=null && inRange.test(map.point(id)))) {
                List<Point> path=new ArrayList<>();
                for (int i=id; i>=0; i=previous[i]) path.add(map.point(i));
                Collections.reverse(path);
                return List.copyOf(path);
            }
            for (int d=0; d<8; d++) {
                int next=map.neighbor(id,d);
                if (next<0) continue;
                int candidate=cost[id]+(d<4 ? 10 : 14);
                if (seen[next]==generation && cost[next]<=candidate) continue;
                if(blocked!=null && blocked.test(map.point(next))) continue;
                seen[next]=generation;
                cost[next]=candidate;
                previous[next]=id;
                open.add(new Node(next,candidate,octile(next,destination)));
            }
        }
        return List.of();
    }
}
