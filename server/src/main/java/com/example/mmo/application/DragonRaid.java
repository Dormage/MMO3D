package com.example.mmo.application;

import com.example.mmo.game.MonsterPopulation;
import com.example.mmo.persistence.PlayerStore;
import java.sql.SQLException;
import java.util.*;
import static com.example.mmo.application.Battle.*;

/** One shared lair per world. Windups stay in snapshots through recovery so
 * observers joining in flight can seek all the way through touchdown. */
final class DragonRaid {
    static final long COOLDOWN_MS=30*60_000L;
    static final int RAID_SIZE=10;
    private static final String BOSS="black_dragon";
    private final Battle battle;
    final Map<Integer,Windup> casts=new HashMap<>();
    private final Set<Integer> resolved=new HashSet<>();
    private final Map<Integer,Long> contributors=new HashMap<>();
    private PlayerStore store;
    private long ready;
    private boolean wardBroken;

    private final boolean lair;
    DragonRaid(Battle battle) {
        this.battle=battle;
        lair=battle.region.equals("dragon_lair");
    }

    boolean handles(Mob m) {
        return m.species.equals(BOSS) || m.species.startsWith("black_dragon_brood_");
    }

    void attach(PlayerStore db) {
        store=db;
        try { ready=db.broodReady(); }
        catch(SQLException e) { throw new IllegalStateException("Cannot load brood cooldown",e); }
    }

    private void summon() {
        long time=System.currentTimeMillis();
        try {
            if(time<ready) return;
            if(store!=null && !store.claimBrood(time,time+COOLDOWN_MS)) {
                ready=store.broodReady();
                return;
            }
            ready=time+COOLDOWN_MS;
            battle.population.summonBrood(battle.now);
        } catch(SQLException e) {
            System.err.println("Brood summon deferred: "+e.getMessage());
            ready=time+5000;
        }
    }

    void refresh(Set<Integer> live) {
        casts.keySet().retainAll(live);
        resolved.retainAll(live);
        if(lair && !battle.population.awakened() || battle.mobs.values().stream().noneMatch(m->m.species.equals(BOSS) && m.hp>0)) {
            contributors.clear();
            wardBroken=false;
        }
    }

    void recordAttacker(Hero h,Mob m) {
        if(!wardBroken && h.hp>0 && m.species.equals(BOSS)) contributors.put(h.id,battle.now);
    }

    int damage(Hero h,Mob m,int amount,boolean direct) {
        if(!m.species.equals(BOSS)) return amount;
        // Percentage bleed would otherwise outdamage the entire raid.
        if(!direct) amount=Math.min(amount,90);
        if(wardBroken) return amount;
        if(direct && amount>0) recordAttacker(h,m);
        if(m.hp-amount>m.original/10) return amount;
        contributors.entrySet().removeIf(entry->{
            var ally=battle.heroes.get(entry.getKey());
            return ally==null || ally.hp<=0 || battle.now-entry.getValue()>6000 || lair && !MonsterPopulation.inLairChamber(battle.pos(ally));
        });
        if(contributors.size()>=RAID_SIZE) {
            wardBroken=true;
            for(var ally:battle.heroes.values()) ally.message="The obsidian ward shatters!";
            return amount;
        }
        if(direct) h.message="Obsidian ward · "+contributors.size()+"/"+RAID_SIZE+" living attackers in the chamber within 60s";
        return Math.max(0,m.hp-m.original/10);
    }

    void turn(Mob m) {
        var pop=battle.population;
        long tick=battle.now;
        boolean adult=m.species.equals(BOSS);
        if(lair && !pop.awakened() && m.target==0) {
            m.clearEffects();
            m.hp=m.max=m.original;
            m.impact=m.nextAttack=m.casts=0;
            casts.remove(m.id);
            pop.control(m.id,0,100);
            return;
        }
        battle.effects(m);
        if(m.hp<=0) { casts.remove(m.id); return; }
        if(lair && !adult && battle.mobs.values().stream().noneMatch(b->b.hp>0 && b.species.equals(BOSS))) return;
        var cast=casts.get(m.id);
        boolean stunned=m.count("bonk_stun")+m.count("aspis_stun")>0;
        if(cast!=null) {
            // A committed adult flight cannot be clipped by a mid-air stun.
            if(!adult && !resolved.contains(m.id) && (stunned || m.impact==0)) {
                m.impact=0;
                casts.remove(m.id);
            } else if(tick>=cast.end() && resolved.add(m.id)) {
                resolve(m,cast,adult);
                m.impact=0;
            }
            if(tick>=m.nextAttack-30) casts.remove(m.id);
        }
        var victim=battle.heroes.get(m.target);
        if(victim!=null && victim.hp>0 && tick>=m.nextAttack && !casts.containsKey(m.id)) {
            boolean call=lair && adult && System.currentTimeMillis()>=ready;
            if(call || (!stunned && (adult || m.count("silenced")==0) && battle.inRange(victim,m,m.reach))) {
                String skill;
                if(call) skill="call_brood";
                else if(adult) skill=switch(m.casts++%4) {
                    case 0 -> "nullfire";
                    case 1 -> "wingstorm";
                    case 2 -> "rend";
                    default -> "cataclysm";
                };
                else skill=++m.casts%3==0?"nova":"breath";
                int delay=switch(skill) {
                    case "wingstorm" -> 460;
                    case "rend" -> 70;
                    case "breath","nullfire" -> 130;
                    default -> 175;
                };
                int duration=switch(skill) {
                    case "wingstorm" -> 520;
                    case "rend" -> 135;
                    case "breath","nullfire" -> 240;
                    default -> 285;
                };
                double reach=switch(skill) {
                    case "call_brood" -> 0;
                    case "wingstorm" -> 13;
                    case "nullfire" -> 13;
                    case "breath" -> 5;
                    case "rend" -> 10;
                    default -> m.novaRadius;
                };
                var p=battle.pos(victim);
                double yaw=Math.atan2(p.x()-m.point.x(),p.y()-m.point.y());
                resolved.remove(m.id);
                m.victim=victim.id;
                m.windupStart=tick;
                m.impact=tick+delay;
                m.nextAttack=tick+duration+30;
                casts.put(m.id,new Windup(skill,victim.id,tick,m.impact,reach,yaw));
                battle.event("swing",m.id,victim.id,skill,delay);
            }
        }
        boolean hold=casts.containsKey(m.id) || stunned || m.count("nature_root")>0;
        pop.control(m.id,hold?tick+6:0,100+m.moveBonus-slow(m));
    }

    private void resolve(Mob m,Windup cast,boolean adult) {
        String key=cast.key();
        battle.events.add(List.of("monster_impact",m.id,m.victim,key,cast.end()));
        if(key.equals("call_brood")) { summon(); return; }
        boolean slam=key.equals("wingstorm");
        boolean radial=slam || key.equals("cataclysm") || key.equals("nova");
        for(var h:battle.heroes.values()) {
            if(h.hp<=0 || !battle.inRange(h,m,cast.reach()-m.radius)) continue;
            var p=battle.pos(h);
            double dx=p.x()-m.point.x(), dz=p.y()-m.point.y();
            double forward=dx*Math.sin(cast.yaw())+dz*Math.cos(cast.yaw());
            if(!radial && forward<Math.hypot(dx,dz)*(key.equals("rend")?.15:.86)) continue;
            int loss=battle.mitigate(h,radial?m.novaPower:m.power,m.id);
            if(loss>0 && loss<h.hp) {
                if(slam || key.equals("cataclysm") || m.species.endsWith("_thunder") && radial)
                    battle.apply(h,"bonk_stun",6,1,1,-m.id,adult?150:65);
                else if(m.species.endsWith("_fire")) battle.apply(h,"burn",6,3,7,-m.id,500);
                else if(m.species.endsWith("_frost")) battle.apply(h,"chilled",6,2,4,-m.id,350);
            }
            battle.monsterDamage(m.id,h,loss);
        }
    }
}
