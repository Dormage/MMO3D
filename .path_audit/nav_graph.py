#!/usr/bin/env python3
import struct, heapq, math, sys
from collections import defaultdict
from pathlib import Path
from analyze import parse_nav

STEP_M=0.5

class Graph:
    def __init__(self, nav):
        self.nav=nav
        self.nodes=nav['nodes']
        self.pos=[((x+.5)*0.5,(y+.5)*0.5,h/1000.0) for x,y,h,e in self.nodes]
        self.by_cell=defaultdict(list)
        for i,(x,y,h,e) in enumerate(self.nodes): self.by_cell[(x,y)].append(i)
        self.cache={}
    def col(self,id): return self.nodes[id][0]
    def row(self,id): return self.nodes[id][1]
    def neighbor(self,u,d):
        edges=self.nodes[u][3]
        if d<4: return edges[d]
        a=(d-4)//2
        b=2+(d&1)
        x=edges[a]; y=edges[b]
        if x<0 or y<0: return -1
        dest=self.nodes[x][3][b]
        if dest>=0 and dest==self.nodes[y][3][a] and abs(self.nodes[dest][2]-self.nodes[u][2])<=500:
            return dest
        return -1
    def h(self,a,b):
        dx=abs(self.col(a)-self.col(b)); dy=abs(self.row(a)-self.row(b))
        return 10*max(dx,dy)+4*min(dx,dy)
    def path(self,start,goal,budget=100000):
        if start<0 or goal<0: return []
        key=(start,goal)
        if key in self.cache: return self.cache[key]
        nodes=self.nodes
        openh=[(self.h(start,goal),0,start)]
        g={start:0}; prev={start:-1}; closed=set(); count=0
        while openh and count<budget:
            f,c,u=heapq.heappop(openh)
            if u in closed: continue
            closed.add(u); count+=1
            if u==goal:
                path=[]; cur=goal
                while cur>=0:
                    path.append(cur); cur=prev[cur]
                path.reverse(); self.cache[key]=path; return path
            for d in range(8):
                e=self.neighbor(u,d)
                if e<0 or e in closed: continue
                ng=c+(10 if d<4 else 14)
                if ng < g.get(e,10**18):
                    g[e]=ng; prev[e]=u
                    heapq.heappush(openh,(ng+self.h(e,goal),ng,e))
        self.cache[key]=[]
        return []
    def length(self,path):
        if len(path)<2: return 0.0
        total=0.0
        for a,b in zip(path,path[1:]):
            dx=abs(self.col(a)-self.col(b)); dy=abs(self.row(a)-self.row(b))
            total += 0.5 if dx+dy==1 else math.sqrt(2)*0.5
        return total

def load_graph(region):
    return Graph(parse_nav(str(Path(__file__).resolve().parent.parent / 'backend_v2' / 'maps' / f'{region}.nav')))
