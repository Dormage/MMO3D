package com.example.mmo.application;

import com.example.mmo.application.MovementDispatcher.Session;
import com.example.mmo.game.*;
import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.protocol.MessageType;
import java.nio.ByteBuffer;
import java.sql.SQLException;
import java.util.*;

/** Owned by the simulation loop. The permanent hero and town location never enter ranked combat. */
final class Arena {
    static final int SERVICE=118;
    static final long INVITE=3000, COUNTDOWN=300, LIMIT=30000;
    record Offer(int id,Session from,Session to,long until) {}
    static final class Match {
        final Session a,b;
        final int id;
        final long start;
        final String key,title;
        final Battle battle;
        final List<Session> viewers=new ArrayList<>();
        long exit;
        String result="";
        Match(int id,Session a,Session b,long now,World world) {
            this.id=id; this.a=a; this.b=b;
            start=now+COUNTDOWN;
            key="arena-"+id;
            title=a.hero.name+" vs "+b.hero.name;
            battle=new Battle(world,"arena",null);
            battle.now=now;
        }
    }
    private final MovementDispatcher dispatcher;
    private final World world;
    private final PlayerStore store;
    private final Collection<Session> sessions;
    private final Map<String,Battle> battles;
    private final Map<Integer,Match> matches=new LinkedHashMap<>();
    private final List<Offer> offers=new ArrayList<>();
    private int serial;
    Arena(MovementDispatcher dispatcher, World world, PlayerStore store, Collection<Session> sessions, Map<String,Battle> battles) {
        this.dispatcher=dispatcher; this.world=world; this.store=store; this.sessions=sessions; this.battles=battles;
    }
    private void send(Session s,Object data) {
        dispatcher.json(s,MessageType.ARENA_UPDATE,InventoryService.JSON.toJson(data));
    }
    private void tell(Session s,String text) { send(s,Map.of("type","notice","text",text)); }
    private boolean available(Session s) {
        return s!=null && s.expires==0 && !s.transferring && s.match==null && s.hero.hp>0 && s.hero.opponent==0 && !dispatcher.activeCombat(s);
    }
    private boolean atDesk(Session s) { return available(s) && world.nearService(s.id,SERVICE); }
    private boolean busy(Session s) { return offers.stream().anyMatch(o->o.from==s || o.to==s); }
    private void list(Session s) throws SQLException {
        var rivals=new ArrayList<Object>();
        for(var peer:sessions) if(available(peer) && s.region.equals(peer.region) && !busy(peer) && peer.connection.getAccountId()!=s.connection.getAccountId())
            rivals.add(Map.of("id",peer.id,"name",peer.hero.name+"  @"+peer.connection.getUsername()));
        var games=new ArrayList<Object>();
        for(var m:matches.values()) if(m.exit==0) games.add(Map.of("id",m.id,"title",m.title));
        send(s,Map.of("type","list","players",rivals,"matches",games,"ranking",store.arenaRanking()));
    }
    // 0 list, 1 invite, 2 accept, 3 decline, 4 watch, 5 leave spectator camera.
    void request(Session s,ByteBuffer data,long now) {
        if(data.remaining()!=5) return;
        int op=data.get()&255, id=data.getInt();
        if(s.match!=null) {
            if(op==5 && s.viewing) restore(s,"Left spectator view.");
            return;
        }
        if(op==2 || op==3) {
            var o=offers.stream().filter(v->v.id==id && v.to==s).findFirst().orElse(null);
            if(o==null) return;
            offers.remove(o);
            if(op==3) { tell(o.from,s.hero.name+" declined."); return; }
            if(now>=o.until || !atDesk(o.from) || !available(s) || !o.from.region.equals(s.region)) {
                tell(s,"Invitation expired."); tell(o.from,"Invitation expired."); return;
            }
            var m=new Match(id,o.from,s,now,world);
            matches.put(id,m);
            battles.put(m.key,m.battle);
            enter(m,m.a,-1); enter(m,m.b,1);
            return;
        }
        if(!atDesk(s)) { tell(s,"Talk to Varric nearby."); return; }
        if(op==0) {
            try { list(s); } catch(SQLException e) { e.printStackTrace(); tell(s,"Rankings unavailable."); }
        } else if(op==1) {
            var peer=sessions.stream().filter(v->v.id==id).findFirst().orElse(null);
            if(!available(peer) || !s.region.equals(peer.region) || busy(s) || busy(peer) || peer.connection.getAccountId()==s.connection.getAccountId()) {
                tell(s,"Challenger unavailable."); return;
            }
            var offer=new Offer(++serial,s,peer,now+INVITE);
            offers.add(offer);
            send(peer,Map.of("type","invite","id",serial,"name",s.hero.name+" @"+s.connection.getUsername(),"until",offer.until));
            tell(s,"Challenge sent. Stay near Varric for 30 seconds.");
        } else if(op==4) {
            var m=matches.get(id);
            if(m==null || m.exit!=0 || busy(s)) { tell(s,"Match unavailable."); return; }
            enter(m,s,0);
        }
    }
    private void enter(Match m,Session s,int side) {
        s.home=world.location(s.id);
        s.homeRegion=s.region;
        dispatcher.leaveBattle(s);
        s.original=s.hero;
        s.match=m; s.viewing=side==0; s.region=m.key;
        s.hero=new Battle.Hero(s.id,s.inventory);
        s.hero.name=s.original.name;
        if(s.viewing) m.viewers.add(s);
        else m.battle.heroes.put(s.id,s.hero);
        world.enterCourt(s.id,side);
        s.initial=true;
        sync(s);
    }
    void sync(Session s) {
        var m=s.match;
        if(m==null) { send(s,Map.of("type","return","text","")); return; }
        send(s,Map.of("type","enter","title",m.title,"start",m.start,"end",m.start+LIMIT,
                "watch",s.viewing,"a",m.a.id,"b",m.b.id));
    }
    private void restore(Session s,String text) {
        s.match.viewers.remove(s);
        s.region=s.homeRegion;
        s.homeRegion=null;
        world.despawn(s.id);
        world.restore(s.id,s.region,s.home);
        s.hero=s.original;
        s.original=null; s.home=null; s.match=null; s.viewing=false;
        battles.get(s.region).heroes.put(s.id,s.hero);
        s.initial=true;
        send(s,Map.of("type","return","text",text));
    }
    void before(long now) {
        offers.removeIf(o->{
            if(now<o.until && atDesk(o.from) && available(o.to)) return false;
            tell(o.from,"Challenge expired.");
            send(o.to,Map.of("type","expired","id",o.id));
            return true;
        });
    }
    void after(long now) {
        for(var m:List.copyOf(matches.values())) {
            if(m.exit!=0) {
                if(now>=m.exit) finish(m);
                continue;
            }
            boolean a=m.a.hero.hp<=0,b=m.b.hero.hp<=0;
            if(a || b || now>=m.start+LIMIT) {
                // Keep the final pose visible without letting queued hits change the outcome.
                m.battle.settleArena(now);
                resolve(m,a==b?0:a?-1:1);
                m.exit=now+125;
            }
        }
    }
    private void resolve(Match m,int score) {
        m.result=score==0?"Draw":(score>0?m.a:m.b).hero.name+" wins";
        try { store.rateArena(m.a.id,m.b.id,score); }
        catch(SQLException e) { e.printStackTrace(); m.result+=" · rating unavailable"; }
    }
    private void finish(Match m) {
        matches.remove(m.id); battles.remove(m.key);
        for(var v:List.copyOf(m.viewers)) restore(v,m.result);
        restore(m.a,m.result); restore(m.b,m.result);
    }
    void retire(Session s) {
        offers.removeIf(o->{
            if(o.from!=s && o.to!=s) return false;
            if(o.from==s) send(o.to,Map.of("type","expired","id",o.id));
            else tell(o.from,"Opponent left.");
            return true;
        });
        if(s.match==null) return;
        if(s.viewing) { restore(s,""); return; }
        var m=s.match;
        if(m.exit==0) resolve(m,s==m.a?-1:1);
        finish(m);
    }
}
