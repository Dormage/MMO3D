package com.example.mmo.application;

import com.example.mmo.application.MovementDispatcher.Session;
import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.protocol.MessageType;
import java.sql.SQLException;
import java.util.*;
import static com.example.mmo.application.InventoryService.*;

/** Owned by the game loop. Offers never reserve or move inventory before mutual consent. */
final class Social {
    static final class Party {
        final Set<Session> members=new LinkedHashSet<>();
    }
    static Battle.Hero hero(Session s) { return s.original==null?s.hero:s.original; }
    static Party party(Session s) { return hero(s).party; }
    record Invite(Session from,long until) {}
    record Request(String action,int id,String slot,long uid,long gold,long version) {}
    record Offer(String slot,Item item,long gold,long revision) {}
    static final class Trade {
        final Session a,b;
        final Map<Session,Offer> offers=new HashMap<>();
        final Set<Session> agreed=new HashSet<>();
        long version,until;
        Trade(Session a,Session b) { this.a=a; this.b=b; }
        Session other(Session s) { return s==a?b:a; }
    }
    final Map<Session,Invite> invites=new HashMap<>();
    final Map<Session,Trade> trades=new HashMap<>();
    final MovementDispatcher dispatcher;
    final PlayerStore store;
    long serial;
    Social(MovementDispatcher dispatcher,PlayerStore store) {
        this.dispatcher=dispatcher;
        this.store=store;
    }
    void send(Session s,Object data) {
        if(s.expires==0 && !s.transferring)
            dispatcher.json(s,MessageType.SOCIAL_UPDATE,JSON.toJson(data));
    }
    void roster(Session s) {
        var p=party(s);
        send(s,Map.of("type","party","members",p==null?List.of():p.members.stream().map(m->hero(m).name).toList()));
    }
    void leave(Session s) {
        var p=party(s);
        if(p==null) return;
        p.members.remove(s);
        hero(s).party=null;
        if(p.members.size()==1) hero(p.members.iterator().next()).party=null;
        p.members.forEach(this::roster);
    }
    void retire(Session s) {
        leave(s);
        invites.remove(s);
        invites.values().removeIf(i->i.from==s);
        cancel(trades.get(s),"Trade cancelled.");
    }
    static boolean available(Session s) {
        return s!=null && s.match==null && s.expires==0 && !s.transferring && s.hero.hp>0;
    }
    static boolean near(Session a,Session b,Battle battle,long tick) {
        return available(a) && available(b) && a!=b && a.region.equals(b.region)
            && a.hero.combat(tick)==0 && b.hero.combat(tick)==0 && a.hero.opponent==0 && b.hero.opponent==0
            && Battle.distance(battle.pos(a.hero),battle.pos(b.hero))<=6;
    }
    void tick(long tick,Map<String,Battle> battles) {
        invites.values().removeIf(i->tick>=i.until);
        for(var t:new HashSet<>(trades.values()))
            if(tick>=t.until || !near(t.a,t.b,battles.get(t.a.region),tick)) cancel(t,"Trade expired or interrupted.");
    }
    void request(Session s,String payload,Battle battle,long tick,Collection<Session> online) {
        try {
            var r=JSON.fromJson(payload,Request.class);
            require(r!=null && r.action!=null && available(s),"Action unavailable.");
            var other=online.stream().filter(p->p.id==r.id).findFirst().orElse(null);
            switch(r.action) {
                case "inspect" -> {
                    var target=battle.inspectable(s.hero,r.id);
                    require(target!=null,"Target unavailable.");
                    var stats=new TreeMap<String,Integer>();
                    stats.put("health",target.hp);
                    stats.put("maximum_health",target.max);
                    if(target instanceof Battle.Hero h) {
                        stats.putAll(h.stats);
                        stats.put("attack_power",h.attackPower());
                        stats.put("skill_power",h.skillPower());
                        stats.put("defense",Battle.defense(h));
                        send(s,Map.of("type","inspect","player",h.id,"name",h.name,"stats",stats,"gear",h.worn));
                    } else if(target instanceof Battle.Mob m) {
                        stats.put("attack_power",m.attack);
                        stats.put("defense",m.defense);
                        stats.put("skill_power",m.skillPower);
                        stats.put("combat_speed_percent",m.speed);
                        send(s,Map.of("type","inspect","name",m.species,"stats",stats,"gear",Map.of()));
                    }
                }
                case "invite" -> {
                    require(available(other) && other!=s && s.region.equals(other.region) && party(other)==null,
                            "Select an ungrouped player nearby.");
                    require(party(s)==null || party(s).members.size()<5,"Party full.");
                    require(!invites.containsKey(other),"Invitation pending.");
                    invites.put(other,new Invite(s,tick+3000));
                    send(other,Map.of("type","invite","id",s.id,"name",s.hero.name));
                    dispatcher.notice(s,"Party invitation sent.");
                }
                case "accept","decline" -> {
                    var invite=invites.get(s);
                    require(invite!=null && invite.from==other && tick<invite.until,"Invitation expired.");
                    invites.remove(s);
                    if(r.action.equals("decline")) { dispatcher.notice(other,"Party invitation declined."); return; }
                    require(available(other) && party(s)==null && other.region.equals(s.region),"Invitation unavailable.");
                    var p=party(other)==null?new Party():party(other);
                    require(p.members.size()<5,"Party full.");
                    p.members.add(other);
                    p.members.add(s);
                    other.hero.party=s.hero.party=p;
                    p.members.forEach(this::roster);
                }
                case "leave" -> { leave(s); roster(s); }
                case "trade" -> {
                    require(near(s,other,battle,tick),"Stand within 6 m, outside combat.");
                    require(!trades.containsKey(s) && !trades.containsKey(other),"Already trading.");
                    var t=new Trade(s,other);
                    trades.put(s,t);
                    trades.put(other,t);
                    t.version=++serial;
                    t.until=tick+6000;
                    update(t);
                }
                case "offer","confirm","cancel" -> {
                    var t=trades.get(s);
                    require(t!=null && t.other(s)==other,"Trade closed.");
                    if(r.action.equals("cancel")) { cancel(t,"Trade cancelled."); return; }
                    require(t.version==r.version,"Offer changed. Review it again.");
                    if(!near(s,other,battle,tick) || tick>=t.until) { cancel(t,"Trade unavailable."); return; }
                    if(r.action.equals("offer")) {
                        var bag=s.inventory.tradeCopy();
                        require(r.gold>=0 && r.gold<=bag.gold,"Invalid gold amount.");
                        Item item=null;
                        if(r.slot!=null && !r.slot.isEmpty()) {
                            item=bag.slots.get(r.slot);
                            require(numbered(r.slot,BAG) && item!=null && item.uid()==r.uid &&
                                    !item.key().equals("venom_extractor"),"Invalid item.");
                        }
                        t.offers.put(s,new Offer(r.slot,item,r.gold,bag.rev));
                        t.agreed.clear();
                        t.version=++serial;
                    } else {
                        require(!t.offers.isEmpty() && t.offers.values().stream().anyMatch(o->o.gold>0 || o.item!=null),"Offer an item or gold first.");
                        t.agreed.add(s);
                        if(t.agreed.size()==2) { settle(t); return; }
                    }
                    update(t);
                }
                default -> throw new IllegalArgumentException("Unknown social action.");
            }
        } catch(IllegalArgumentException | com.google.gson.JsonParseException e) {
            if(trades.containsKey(s)) update(trades.get(s));
            dispatcher.notice(s,e instanceof IllegalArgumentException?e.getMessage():"Invalid request.");
        }
    }
    void update(Trade t) {
        for(var s:List.of(t.a,t.b)) {
            var peer=t.other(s);
            var blank=new Offer("",null,0,0);
            send(s,Map.of("type","trade","id",peer.id,"name",peer.hero.name,"version",t.version,
                    "mine",t.offers.getOrDefault(s,blank),"theirs",t.offers.getOrDefault(peer,blank),
                    "ready",t.agreed.contains(s),"peerReady",t.agreed.contains(peer)));
        }
    }
    void cancel(Trade t,String message) {
        if(t==null) return;
        for(var s:List.of(t.a,t.b)) {
            trades.remove(s);
            send(s,Map.of("type","closed","message",message));
        }
    }
    private PlayerStore.TradeSide side(Session s,Bag bag,Trade t) {
        var mine=t.offers.get(s);
        var theirs=t.offers.get(t.other(s));
        String instance=null;
        if(mine!=null) {
            require(bag.rev==mine.revision && bag.gold>=mine.gold,"Offer changed.");
            bag.gold-=mine.gold;
            if(mine.item!=null) {
                require(mine.item.equals(bag.slots.remove(mine.slot)),"Item moved.");
                instance=mine.item.instanceId();
            }
        }
        if(theirs!=null) {
            bag.gold=Math.addExact(bag.gold,theirs.gold);
            var i=theirs.item;
            if(i!=null) store(bag.slots,new Item(++bag.serial,i.key(),i.tier(),i.count(),i.definition(),i.instanceId(),i.craftedBy()),BAG);
        }
        long revision=bag.rev++;
        String json=JSON.toJson(bag);
        require(json.length()<=60000,"Inventory too large.");
        return new PlayerStore.TradeSide(s.id,revision,json,instance);
    }
    private void settle(Trade t) {
        var a=t.a.inventory.tradeCopy();
        var b=t.b.inventory.tradeCopy();
        try {
            store.exchange(side(t.a,a,t),side(t.b,b,t));
        } catch(SQLException | IllegalArgumentException | ArithmeticException e) {
            if(e instanceof SQLException) e.printStackTrace();
            cancel(t,"Trade cancelled. Check inventory space and offers.");
            return;
        }
        t.a.inventory.install(a);
        t.b.inventory.install(b);
        for(var s:List.of(t.a,t.b)) s.inventory.quests().touchInventory();
        cancel(t,"Trade complete.");
    }
}
