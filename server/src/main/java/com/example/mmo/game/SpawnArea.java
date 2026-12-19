package com.example.mmo.game;

import com.example.mmo.game.navigation.NavigationMap.Point;
import java.awt.geom.Line2D;
import java.awt.geom.Path2D;
import java.util.*;

/** Indices refer to the ordered site list for this species, never to live actor IDs. */
public record SpawnArea(int id,String species,double[][] vertices,int[] indices,int count) {
    public static List<SpawnArea> validate(List<SpawnArea> input,Set<String> types) {
        if(input==null) return List.of(); // pre-polygon files
        var ids=new HashSet<Integer>();
        if(input.size()>128) throw new IllegalArgumentException("At most 128 polygons per layer.");
        for(var a:input) {
            if(a==null || a.id<1 || !ids.add(a.id) || a.species==null || !types.contains(a.species) ||
                    a.vertices==null || a.vertices.length<3 || a.vertices.length>128 ||
                    a.indices==null || a.indices.length==0 || a.count<0 || a.count>a.indices.length)
                throw new IllegalArgumentException("Invalid polygon, species or active limit.");
            a.shape();
        }
        return List.copyOf(input);
    }

    private Path2D.Double shape() {
        var path=new Path2D.Double();
        for(int i=0;i<vertices.length;i++) {
            var v=vertices[i];
            if(v==null || v.length!=2 || !(Math.abs(v[0])<=500 && Math.abs(v[1])<=500))
                throw new IllegalArgumentException("Invalid polygon vertex.");
            if(i==0) path.moveTo(v[0],v[1]); else path.lineTo(v[0],v[1]);
        }
        path.closePath();
        int n=vertices.length;
        for(int i=0;i<n;i++) {
            var a=vertices[i]; var b=vertices[(i+1)%n];
            if(a[0]==b[0] && a[1]==b[1]) throw new IllegalArgumentException("Duplicate polygon vertex.");
            for(int j=i+2;j<n;j++) {
                if(i==0 && j==n-1) continue;
                var c=vertices[j]; var d=vertices[(j+1)%n];
                if(Line2D.linesIntersect(a[0],a[1],b[0],b[1],c[0],c[1],d[0],d[1]))
                    throw new IllegalArgumentException("Polygon edges cannot cross.");
            }
        }
        return path;
    }

    public record Pool(int id,List<Point> points,int count) {}
    public static List<Pool> split(List<SpawnArea> areas,String type,List<Point> points,int manual,int max) {
        var result=new ArrayList<Pool>();
        var claimed=new BitSet();
        int total=manual;
        for(var a:areas) if(a.species.equals(type)) {
            var path=a.shape();
            var group=new ArrayList<Point>();
            for(int i:a.indices) {
                if(i<0 || i>=points.size() || claimed.get(i))
                    throw new IllegalArgumentException("Each point belongs to at most one polygon.");
                var p=points.get(i);
                if(!path.contains(p.x()/1000.,p.y()/1000.))
                    throw new IllegalArgumentException(type+" point outside its polygon.");
                claimed.set(i);
                group.add(p);
            }
            total+=a.count;
            result.add(new Pool(a.id,List.copyOf(group),a.count));
        }
        if(total>max || points.size()-claimed.cardinality()<manual)
            throw new IllegalArgumentException("Check manual and polygon limits for "+type+".");
        var loose=new ArrayList<Point>();
        for(int i=0;i<points.size();i++) if(!claimed.get(i)) loose.add(points.get(i));
        result.addFirst(new Pool(0,List.copyOf(loose),manual));
        return result;
    }
}
