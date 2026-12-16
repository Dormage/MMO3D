package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap.Point;
import com.google.gson.*;
import java.util.*;
import static com.example.mmo.application.InventoryService.*;

/** Region-local monster and duel simulation. Times are absolute server ticks, never client timestamps. */
final class Battle {
    static final int STEP_TICKS=5;
    // Private definitions never enter GEAR, the inventory, shop, recipe or drop catalogs.
    static final JsonObject PRIVATE_ITEMS=read("monster_items.json");
    static final JsonObject BUILDS=read("monster_builds.json");
    static final JsonObject BOOK=read("../data/abilities.json");
    static final String[] SLOTS={"main_hand","main_hand","off_hand","helmet","chest","legs","boots"};
    static final int[] STACKS={0,2,3,4,5,6,8};
    static final Map<String,JsonObject> MODELS=new HashMap<>();
    static {
        for(String area:List.of("island","graveyard","desert","wetlands","ruins2"))
            for(var row:read("../data/"+area+"_monsters.json").getAsJsonArray("actors")) model(row);
    }
    static void model(JsonElement row) {
        var obj=row.getAsJsonObject();
        MODELS.put(obj.get("key").getAsString(),obj);
    }
    static int value(JsonObject row,String key) { return row.has(key)?row.get(key).getAsInt():0; }
    static String base(String key) { return key.replaceFirst("_t[1-6]$",""); }
    static int tier(String key) { return key.endsWith("attack")?1:Character.digit(key.charAt(key.length()-1),10); }
    static double distance(Point a,Point b) {
        long h=(long)a.height()-b.height();
        return Math.sqrt(a.horizontal().distanceSquared(b.horizontal())+h*h)/1000;
    }
    static final class Effect {
        int count,tier,source,absorbed;
        long end,next;
    }
    static class Unit {
        int id,hp,max,original;
        long impact;
        double radius=.4;
        long nextAttack;
        final Map<String,Effect> effects=new TreeMap<>();
        final Map<Integer,Effect> disruption=new HashMap<>();
        int count(String k) { var e=effects.get(k); return e==null?0:e.count; }
        int take(String k) { int n=count(k); effects.remove(k); return n; }
        void heal(int n) { if(hp>0) hp=Math.min(max,hp+n); }
    }
    record Cast(int slot,String key,int victim,long start,long end) {}
    static final class Hero extends Unit {
        final InventoryService bag;
        Gathering.Node work;
        int workId;
        final Map<Long,Long> cooldown=new HashMap<>();
        Map<String,Item> worn=Map.of();
        final Map<String,Integer> stats=new HashMap<>();
        int target,dx,dz=1,opponent,queued;
        String name="";
        boolean invited;
        long expires;
        Point duelStart;
        boolean active() { return duelStart!=null; }
        boolean controlled() { return count("bone_prison")+count("bonk_stun")+count("aspis_stun")>0; }
        boolean rooted() { return controlled() || count("nature_root")>0; }
        long gcd,revive,route,rest;
        Cast cast;
        String message="";
        boolean loot;
        Hero(int id,InventoryService bag) {
            this.id=id;
            this.bag=bag;
            equip(0);
            hp=max;
        }
        record Saved(int hp,long revive,long gcd,long nextAttack,Map<Long,Long> cooldown) {}
        String save(long now) {
            long offset=System.currentTimeMillis()/10-now;
            var deadlines=new TreeMap<Long,Long>();
            cooldown.forEach((uid,end)->{ if(end>now) deadlines.put(uid,end+offset); });
            return JSON.toJson(new Saved(hp,hp==0?revive+offset:0,gcd>now?gcd+offset:0,
                    nextAttack>now?nextAttack+offset:0,deadlines));
        }
        void restore(String data,long now) {
            if(data==null) return;
            var saved=JSON.fromJson(data,Saved.class);
            long offset=System.currentTimeMillis()/10-now;
            hp=Math.clamp(saved.hp,0,max);
            revive=saved.revive-offset;
            gcd=saved.gcd-offset;
            nextAttack=saved.nextAttack-offset;
            saved.cooldown.forEach((uid,end)->{ if(end-offset>now) cooldown.put(uid,end-offset); });
        }
        int stat(String k) { return stats.getOrDefault(k,0); }
        int neck(String k) {
            var n=worn.get("neck");
            return n!=null && n.key().equals(k)?10+n.tier()*5:0;
        }
        static JsonObject gear(Item item) {
            if(item==null || !GEAR.has(item.key())) return new JsonObject();
            return GEAR.getAsJsonObject(item.key()).getAsJsonObject("tiers").getAsJsonObject(""+item.tier());
        }
        String action(int slot) {
            var row=gear(worn.get(SLOTS[slot]));
            String field=slot==0?"attack":"skill";
            return row.has(field)?row.get(field).getAsString():slot==0?"melee_auto_attack":"";
        }
        void equip(long tick) {
            var latest=bag.equipment();
            stats.clear();
            stats.putAll(Map.of("attack_power",10,"skill_power",10,"defense",10,"max_hp",500,"base_regen",1));
            latest.forEach((slot,item)->{
                if(tick>0 && !item.equals(worn.get(slot))) cooldown.merge(item.uid(),tick+500,Math::max);
                var mods=gear(item).getAsJsonObject("stats");
                if(mods!=null) addStats(stats,mods);
            });
            worn=latest;
            original=max=stat("max_hp");
            hp=Math.min(hp,max);
        }
        int speed() {
            return Math.max(10,100+stat("combat_speed_percent")+30*count("flow")+5*count("trained_shot")+5*count("hunters_speed")+count("veilstitch_skill_speed_t1"));
        }
        long adjusted(int ms) { return Math.max(0,ms*10L/speed()); }
        long cooldown(int ms) { return ms*Math.max(10,100-stat("cooldown_reduction_percent")-5*count("cooldown_focus"))/1000L; }
    }
    static void addStats(Map<String,Integer> stats,JsonObject mods) {
        for(var e:mods.entrySet()) {
            if(e.getKey().equals("resource_type")) continue;
            stats.merge(e.getKey(),e.getValue().getAsInt(),Integer::sum);
        }
    }

    static final class Mob extends Unit {
        final String species;

        Point point;
        int target,victim;
        double reach=1.6;
        int delay=38,interval=155,power=48;
        int defense,attack=10,magic=10,speed=100,reduction;
        long windupStart;
        String basic="",skill="",pending="";
        final List<String> skills=new ArrayList<>();
        final Map<String,Long> cooldowns=new HashMap<>();
        int moveBonus,regen,enragedDelay,enragedInterval,stacks,innateTier;
        long nextHeal, prisonTicks, prisonEnd;
        int prisoner, seals;
        int wardTicks, wardOwner, novaRadius, novaPower, casts;
        long wardEnd;
        boolean nova;
        boolean collector() { return species.equals("veyl"); }
        String castKey() { return nova ? (collector()?"shared_tithe":"eclipse_nova") : pending.isEmpty()?innate:pending; }
        String areaEvent="",onHit="",innate="";
        Mob(MonsterPopulation.View v) {
            species=v.species();
            id=v.id();
            var model=MODELS.get(species);
            radius=model.get("radius").getAsDouble();
            var spec=BUILDS.getAsJsonObject(species);
            if(spec==null) throw new IllegalArgumentException("No monster build: "+species);
            var equipped=new HashMap<String,JsonObject>();
            var slots=new HashMap<String,Integer>();
            var stats=new HashMap<String,Integer>();
            for(var item:spec.getAsJsonObject("build").getAsJsonArray("items")) {
                String name=item.getAsString();
                var gear=PRIVATE_ITEMS.getAsJsonObject(name);
                String slot="main_hand";
                if(gear==null) {
                    var type=GEAR.getAsJsonObject(base(name));
                    if(type==null || !name.matches(".+_t[1-6]")) throw invalid(name);
                    gear=type.getAsJsonObject("tiers").getAsJsonObject(""+tier(name));
                    slot=type.get("slot").getAsString();
                    if(gear!=null && gear.has("attack")) basic=gear.get("attack").getAsString();
                }
                if(gear==null || gear.getAsJsonObject("stats").has("resource_type")
                        || slots.merge(slot,1,Integer::sum)>(slot.equals("ring")?2:1)) throw invalid(name);
                addStats(stats,gear.getAsJsonObject("stats"));
                equipped.put(name,gear);
            }
            JsonObject timing=spec;
            for(var item:spec.getAsJsonArray("items_usable_in_combat")) {
                String name=item.getAsString();
                var gear=equipped.remove(name);
                if(gear==null) throw invalid(name);
                if(PRIVATE_ITEMS.has(name)) {
                    timing=gear;
                    innate=gear.get("attack").getAsString();
                    innateTier=tier(name);
                    areaEvent=gear.has("area_event")?gear.get("area_event").getAsString():"";
                    onHit=gear.has("effect")?gear.get("effect").getAsString():"";
                    stacks=value(gear,"stacks");
                    if(!onHit.isEmpty() && (!BOOK.has(onHit)||stacks<1)) throw invalid(name);
                } else {
                    if(!gear.has("skill")) throw invalid(name);
                    String action=gear.get("skill").getAsString();
                    if(!BOOK.has(action) || !gear.has("attack") && !base(action).equals("aspis_shield_slam"))
                        throw invalid(name);
                    skills.add(action);
                }
            }
            if(innate.isEmpty() && !BOOK.has(basic)) throw invalid("missing combat weapon");
            skill=skills.isEmpty()?"":skills.getFirst();
            hp=max=original=(model.has("health")?value(model,"health"):500)+stats.getOrDefault("max_hp",0);
            defense=(10+stats.getOrDefault("defense",0))*(100+stats.getOrDefault("defense_percent",0))/100;
            attack=(10+stats.getOrDefault("attack_power",0))*(100+stats.getOrDefault("attack_power_percent",0))/100;
            magic+=stats.getOrDefault("skill_power",0);
            speed=Math.max(10,speed+stats.getOrDefault("combat_speed_percent",0));
            reduction=stats.getOrDefault("cooldown_reduction_percent",0);
            moveBonus=stats.getOrDefault("move_speed_percent",0);
            regen=stats.getOrDefault("base_regen",0);
            reach=timing.has("reach")?timing.get("reach").getAsDouble():value(BOOK.getAsJsonObject(basic),"trigger_range");
            delay=value(timing,"windup_ms")/10;
            interval=value(timing,"interval_ms")/10;
            enragedDelay=value(timing,"enraged_windup_ms")/10;
            enragedInterval=value(timing,"enraged_interval_ms")/10;
            wardTicks=value(timing,"ward_ms")/10;
            novaRadius=value(timing,"nova_radius");
            novaPower=value(timing,"nova_power");
            prisonTicks=value(timing,"bone_prison_ms")/10;
            power=value(timing,"base_power")+magic;
        }
        IllegalArgumentException invalid(String item) {
            return new IllegalArgumentException("Invalid monster loadout for "+species+": "+item);
        }
    }

    final Map<Integer,Hero> heroes=new LinkedHashMap<>();
    final Map<Integer,Mob> mobs=new LinkedHashMap<>();
    final List<Object> events=new ArrayList<>();
    final Gathering gathering;
    final World world;
    final String region;
    final MonsterPopulation population;
    long now;
    Battle(World world,String region,MonsterPopulation population) {
        this.world=world;
        this.region=region;
        this.population=population;
        gathering=new Gathering(world,region,new Random());
    }
    Point pos(Hero h) { return world.snapshot(h.id).position(); }
    void challenge(Hero h,int id) {
        var opponent=heroes.get(id);
        if(h.hp<=0 || h.controlled() || h.opponent!=0 || opponent==null || opponent==h ||
                opponent.hp<=0 || opponent.opponent!=0) return;
        h.opponent=id;
        opponent.opponent=h.id;
        opponent.invited=true;
        h.expires=opponent.expires=now+1500;
        h.message="Duel invitation sent";
    }

    void answer(Hero h,int id,boolean yes) {
        if(id!=h.opponent || !h.invited || h.active()) return;
        var other=heroes.get(id);
        if(!yes || now>=h.expires || other==null || other.hp<=0 || h.hp<=0) {
            endDuel(h,false);
            return;
        }
        h.invited=false;
        for(var player:List.of(h,other)) {
            cancel(player);
            player.duelStart=pos(player);
            player.message="Duel started";
            select(player,-player.opponent);
        }
    }

    void endDuel(Hero h,boolean defeat) {
        if(h.opponent==0) return;
        var opponent=heroes.get(h.opponent);
        for(var player:new Hero[]{h,opponent}) {
            if(player==null) continue;
            if(player.active()) {
                cancel(player);
                player.effects.clear();
                player.disruption.clear();
                player.max=player.original;
                if(defeat) {
                    world.stop(player.id,now);
                    player.hp=player.max;
                    player.cooldown.clear();
                    player.gcd=player.nextAttack=0;
                }
            }
            player.invited=false;
            player.opponent=0;
            player.duelStart=null;
            player.message=defeat?(player==h?"Duel lost":"Duel won"):"Duel ended";
        }
    }

    Unit victim(Hero h,int id) {
        if(id<0) return h.active() && -id==h.opponent?heroes.get(-id):null;
        return mobs.get(id);
    }
    Point location(Unit m) { return m instanceof Hero h?pos(h):((Mob)m).point; }
    Point anchor(Unit m) {
        if(m instanceof Hero h) return world.anchor(h.id);
        var map=world.map(region);
        return map.point(map.nearest(location(m),750,500));
    }
    boolean inRange(Hero h,Unit m,double range) {
        return m!=null && m.hp>0 && distance(pos(h),location(m))<=range+m.radius &&
                world.clear(region,world.anchor(h.id),anchor(m));
    }
    void apply(Unit u,String key,int tier,int count,int cap,int source,long duration) {
        if(u instanceof Hero && (key.endsWith("_stun") || key.equals("nature_root")) && u.take("iron_will_cc_guard")>0) return;
        var e=u.effects.computeIfAbsent(key,k->new Effect());
        e.count=Math.min(cap,count+e.count);
        e.source=source;
        e.tier=tier;
        e.end=now+(duration>0?duration:value(BOOK.getAsJsonObject(key),"duration_ms")/10);
        // The 2D catalog uses duration zero for an untimed combo marker.
        if(e.end==now) e.end=0;
        if(e.next==0) e.next=now+period(key);
    }
    static int period(String k) { return k.equals("curse_dot")?300:k.equals("ramp_run")?50:100; }
    void buff(Hero h,String key,int t,int count,int cap) { apply(h,key,t,count,cap,h.id,0); }
    void debuff(Hero h,Unit m,String key,int t,int count,int cap) { apply(m,key,t,count,cap,h.id,0); }
    void event(String kind,int from,int to,String key,int amount) {
        events.add(List.of(kind,from,to,key,amount));
    }
    void cancel(Hero h) {
        if(h.work!=null && h.work.worker==h.id) h.work.release();
        h.work=null;
        if(h.cast!=null) event("cancel",h.id,0,h.cast.key,0);
        h.cast=null;
        h.queued=0;
        h.target=0;
        if(world.snapshot(h.id).owner()==MovementOwner.COMBAT_CHASE) world.stop(h.id,now);
    }
    void interrupt(Hero h) {
        if(h.cast==null || h.count("interrupt_guard")>0) return;
        if(h.cast.slot>0) {
            var item=h.worn.get(SLOTS[h.cast.slot]);
            h.cooldown.merge(item.uid(),now+h.cooldown(5000),Math::max);
        }
        event("interrupted",h.id,0,h.cast.key,0);
        h.message="Interrupted";
        cancel(h);
    }

    void select(Hero h,int id) {
        if(h.hp<=0) return;
        if(id==0) { cancel(h); return; }
        Unit m=victim(h,id);
        if(m==null || m.hp<=0 || m.count("stealth")>0 || distance(pos(h),location(m))>30) { h.message="Target unavailable"; return; }
        if(h.target==id || h.controlled() || h.cast!=null) return;
        cancel(h);
        world.stop(h.id,now);
        h.take("stealth");
        h.target=id;
        h.route=0;
    }
    static boolean targeted(String key) {
        return value(BOOK.getAsJsonObject(key),"trigger_range")>0 || key.startsWith("kite_guarded_advance");
    }
    void use(Hero h,int slot) {
        if(slot<0 || slot>=SLOTS.length || h.hp<=0 || h.controlled() ||
                world.snapshot(h.id).owner()==MovementOwner.FORCED) return;
        if(slot>0 && h.count("silenced")>0) { h.message="Silenced"; return; }
        if(h.cast!=null) {
            // A click during a basic swing should survive the short execution lock.
            if(slot>0 && h.cast.slot==0) h.queued=slot;
            return;
        }
        if(h.work!=null) cancel(h);
        String key=h.action(slot);
        if(!BOOK.has(key)) { h.message="Equip gear first"; return; }
        var row=BOOK.getAsJsonObject(key);
        boolean basic=slot==0;
        if(!basic && (now<h.gcd || h.cooldown.getOrDefault(h.worn.get(SLOTS[slot]).uid(),0L)>now)) {
            h.message="Ability is not ready"; return;
        }
        if(basic && now<h.nextAttack) return;
        Unit m=victim(h,h.target);
        int range=value(row,"trigger_range");
        if(targeted(key) && !inRange(h,m,range>0?range:10)) {
            if(!basic) h.message="Select a target in clear range";
            return;
        }
        world.stop(h.id,now);
        h.take("stealth");
        long duration=h.adjusted(value(row,"cast_time_ms")+value(row,"execution_time_ms"));
        h.cast=new Cast(slot,key,targeted(key)?h.target:0,now,now+duration);
        if(basic) h.nextAttack=now+h.adjusted(1500);
        else h.gcd=now+Math.max(1,h.cooldown(500));
        event("cast",h.id,h.cast.victim,key,(int)duration);
        if(duration==0) finish(h);
    }
    void finish(Hero h) {
        Cast c=h.cast;
        h.cast=null;
        Unit m=victim(h,c.victim);
        var row=BOOK.getAsJsonObject(c.key);
        int range=value(row,"resolve_range");
        if(!c.key.equals(h.action(c.slot)) || (targeted(c.key) && !inRange(h,m,range>0?range:10))) {
            event("cancel",h.id,0,c.key,0);
            return;
        }
        int t=tier(c.key);
        String id=base(c.key);
        if(c.slot!=0) {
            long cd=h.cooldown(value(row,"cooldown_ms"));
            h.cooldown.put(h.worn.get(SLOTS[c.slot]).uid(),now+cd);
            h.gcd=now+h.cooldown(500);
            h.heal(Math.round(h.stat("skill_power")*h.neck("sunward_amulet")/100f));
            for(var neck:List.of("veilstitch","verdant")) {
                int n=h.neck(neck+"_amulet");
                if(n>0) apply(h,neck+"_skill_speed_t1",t,n,n,h.id,200);
            }
            if(h.neck("nullstone_amulet")>0) h.take("lunge_recovery");
        }
        if(id.equals("kite_guarded_advance") || id.equals("waraxe_blood_rush")) {
            dash(h,m,id.equals("kite_guarded_advance")?3:10);
            if(id.equals("waraxe_blood_rush") && !inRange(h,m,2)) {
                event("cancel",h.id,0,c.key,0);
                h.message="Charge blocked";
                return;
            }
        }
        event("resolve",h.id,c.victim,c.key,0);
        if(c.victim!=0 && !id.equals("kite_guarded_advance")) strike(h,m,c,row);
        else self(h,id,t);
    }

    void dash(Hero h,Unit m,double metres) {
        Point p=pos(h);
        double dx=h.dx,dz=h.dz;
        if(h.rooted()) return;
        if(m!=null) {
            dx=location(m).x()-p.x(); dz=location(m).y()-p.y();
            metres=Math.min(metres,Math.max(0,Math.hypot(dx,dz)/1000-1.4));
        }
        double norm=Math.hypot(dx,dz);
        if(norm==0 || metres<.5) return;
        var map=world.map(region);
        var goal=new Point(p.x()+(int)(dx*metres*1000/norm),p.y()+(int)(dz*metres*1000/norm),p.height());
        int dest=map.nearest(goal,500,700);
        if(dest>=0 && world.clear(region,world.anchor(h.id),map.point(dest))) world.relocate(h.id,map.point(dest));
    }
    void self(Hero h,String id,int t) {
        int n=STACKS[t];
        switch(id) {
            case "round_bash" -> buff(h,"timed_block",t,1,1);
            case "tower_wall" -> {
                buff(h,"tower_wall",t,1,1);
                buff(h,"tower_bubble",t,40+12*t,40+12*t);
                buff(h,"displacement_immune",t,1,1);
            }
            case "kite_guarded_advance" -> buff(h,"kite_guard",t,n,8);
            case "chood_focus" -> { buff(h,"focus_attack_power",t,n,8); buff(h,"focus_skill_power",t,n,8); }
            case "lhelmet_hunters_speed" -> buff(h,"hunters_speed",t,n,8);
            case "coif_cleanse" -> h.effects.keySet().removeIf(k->BOOK.getAsJsonObject(k).get("target").getAsString().equals("enemy") || k.equals("lunge_recovery"));
            case "phelmet_iron_will" -> { buff(h,"iron_will",t,n,8); buff(h,"iron_will_cc_guard",t,1,1); }
            case "robe_time_skip" -> h.cooldown.keySet().removeIf(k->k!=h.worn.get("chest").uid());
            case "tunic_vanish" -> { cancel(h); buff(h,"stealth",t,1,1); }
            case "mail_hauberk_revenge" -> buff(h,"revenge_stack",t,n,50);
            case "plate_chestplate_guardian" -> {
                buff(h,"guardian_shield",t,50+20*t,50+20*t);
                buff(h,"interrupt_guard",t,1,1);
            }
            case "pants_haste" -> { buff(h,"touch_of_nature",t,n,50); buff(h,"cooldown_focus",t,n,8); }
            case "life_charge" -> buff(h,"lifesteal",t,n,8);
            case "leggings_kick" -> { h.heal(20+10*t); buff(h,"patch_up_shield",t,20+10*t,20+10*t); }
            case "pleggings_brace" -> buff(h,"bulwark_shield",t,56+24*t,56+24*t);
            case "shoes_blink" -> { dash(h,null,4); apply(h,"blink_focus",t,1,1,h.id,400); }
            case "lboots_dash" -> dash(h,null,3);
            case "mboots_run_away" -> buff(h,"run_away",t,1,1);
            case "pboots_charge" -> buff(h,"ramp_run",t,1,12);
        }
    }

    void strike(Hero h,Unit m,Cast c,JsonObject row) {
        int t=tier(c.key);
        boolean basic=c.slot==0;
        String id=base(c.key);
        double attack=(h.stat("attack_power")+2*h.count("revenge_stack")+3*h.count("confident_shot"))*
                (1+.01*h.stat("attack_power_percent")+.05*h.count("focus_attack_power"));
        double magic=h.stat("skill_power")*(1+.05*h.count("focus_skill_power"));
        double power=value(row,"base_power")+attack*row.get("attack_power_multiplier").getAsDouble()
                +magic*row.get("skill_power_multiplier").getAsDouble();
        double fraction=(double)m.hp/m.max;
        double gap=distance(pos(h),location(m))-m.radius;

        Effect counter=h.effects.remove("counter_strike");
        if(counter!=null) power*=2.8+.2*counter.tier;
        if(!basic && h.take("blink_focus")>0) power*=1.2;

        if(basic && h.count("blood_rush")>0) debuff(h,m,"guard_cut",t,1,10);
        if(m instanceof Mob) population.retaliate(m.id,h.id);
        else m.impact=((Hero)m).cast==null?0:((Hero)m).cast.end;
        boolean winding=m.impact>0;
        switch(id) {
            case "guard_cut" -> debuff(h,m,"guard_cut",t,1,10);
            case "rend" -> { int stacks=m.take("guard_cut"); if(stacks>0) debuff(h,m,"torn_guard",t,stacks,10); }
            case "poisoned_cut" -> debuff(h,m,"poison_stack",t,t+1,7);
            case "flurry" -> buff(h,"flow",t,1,1);
            case "auto_attack_longsword" -> {
                apply(h,"measured_swing",t,1,3,h.id,0);
                if(h.count("measured_swing")==3) {
                    h.take("measured_swing");
                    power+=3*t;
                    buff(h,"execution_window",t,1,1);
                }
            }
            case "execute" -> { if(h.take("execution_window")>0) power+=5*t; if(fraction<.4) power+=5*t; }
            case "auto_attack_scimitar" -> debuff(h,m,"bleed",t,t,10);
            case "gouge" -> debuff(h,m,"deep_wound",t,1,1);
            case "shatter" -> debuff(h,m,"shattered_defense",t,1,1);
            case "rattle" -> debuff(h,m,"rattled",t,1,1);
            case "bonk" -> {
                if(m.take("rattled")>0 || m.impact>0) apply(m,"bonk_stun",t,1,1,h.id,Math.min(t,5)*100L);
                if(m.impact>0) { m.impact=0; debuff(h,m,"silenced",t,1,1); }
            }
            case "waraxe_blood_rush" -> buff(h,"blood_rush",t,1,1);
            case "auto_attack_trident","auto_attack_long_spear","lunge","impale" -> {
                // In 3D the usable range starts at the edge of the target capsule.
                power=Math.max(1,(int)(Math.round(power)*(.5+.75*Math.clamp(gap,0,2))));
                if(id.equals("auto_attack_trident")) debuff(h,m,"trident_slow",t,1,1);
                if(id.equals("auto_attack_long_spear")) debuff(h,m,"spear_slow",t,1,1);
                if(id.equals("impale") && gap>=2) debuff(h,m,"impale_slow",t,1,1);
            }
            case "reaping_edge" -> { if(fraction<.5) { power+=2; h.heal((int)Math.round(Math.min(m.hp,power)*.1)); } }
            case "harvest" -> h.heal(fraction<.4?50:30);
            case "curse" -> { debuff(h,m,"curse_dot",t,2+t*2,14); return; }
            case "life_fracture" -> {
                // Maximum HP manipulation must not bypass a prison threshold.
                if(m instanceof Mob boss && (boss.prisonTicks>0 || boss.wardTicks>0)) break;
                debuff(h,m,"life_decay",t,1,10);
                m.max=(int)Math.round(m.original*(1-.08*m.count("life_decay")));
                m.hp=Math.min(m.hp,m.max);
            }
            case "kindle","firebolt" -> apply(m,"burn",t,(basic?1:2)+(t-1)/2,5,h.id,400);
            case "auto_attack_s_staff" -> debuff(h,m,"chilled",t,1,1);
            case "dstaff_entangling_roots" -> {
                debuff(h,m,m.take("chilled")>0?"nature_root":"chilled",t,1,1);
                buff(h,"druid_regen",t,1,1);
            }
            case "auto_attack_great_bow" -> buff(h,"trained_shot",t,1,5);
            case "gbow_confident_shot" -> {
                int trained=h.take("trained_shot");
                power+=(t+1)*trained;
                if(trained>0) buff(h,"confident_shot",t,trained,Integer.MAX_VALUE);
            }
            case "auto_attack_recurve_bow" -> {
                var marks=m.disruption.computeIfAbsent(h.id,ignored->new Effect());
                marks.source=h.id;
                marks.tier=t;
                marks.count=Math.min(3,marks.count+1);
                marks.end=now+value(BOOK.getAsJsonObject("disrupt"),"duration_ms")/10;
            }
            case "rbow_silencing_arrow" -> {
                var marks=m.disruption.remove(h.id);
                if(marks!=null && marks.end>now) {
                    apply(m,"silenced",t,1,1,h.id,20+50L*marks.count);
                    m.impact=0;
                }
            }
            case "aspis_shield_slam" -> {
                if(m instanceof Mob monster) {
                    population.push(monster.id,pos(h),now);
                    monster.impact=0;
                } else if(m.count("displacement_immune")==0) {
                    world.push(m.id,pos(h),now);
                }
                debuff(h,m,"aspis_stun",t,1,1);
            }
        }
        if(winding && m instanceof Mob && m.impact==0) event("broken",h.id,m.id,id,0);
        if(basic) power*=1+.01*h.neck("stormglass_amulet");
        int hits=id.equals("impale") || id.equals("auto_attack_trident")?3:1;
        if(m instanceof Hero defender && defender.cast!=null && (m.impact==0 || defender.controlled())
                && defender.count("interrupt_guard")==0) interrupt(defender);
        for(int i=0;i<hits && m.hp>0;i++) {
            int amount=Math.max(1,(int)Math.round(power));
            if(m instanceof Mob monster) {
                int defense=Math.max(0,monster.defense-3*m.count("guard_cut")-10*m.count("torn_guard")-15*m.count("shattered_defense"));
                hit(h,monster,id.equals("lunge")?amount:Math.max(1,amount*100/(100+defense)));
            }
            else if(h.active()) duelHit(h,(Hero)m,amount,id.equals("lunge"));
        }
    }

    void hit(Hero h,Mob m,int damage) {
        hit(h,m,damage,true);
    }

    // Only a new direct strike from a different living character breaks a seal.
    // Periodic damage and remaining hits of the prisoner's combo cannot rescue them.
    void hit(Hero h,Mob m,int damage,boolean direct) {
        if(m.hp<=0) return;
        // Each ward needs two distinct living attackers. DOTs cannot open or break it.
        if(m.wardTicks>0 && m.seals<3) {
            if(m.wardOwner!=0) {
                var owner=heroes.get(m.wardOwner);
                if(!direct || now>=m.wardEnd || owner==null || owner.hp<=0 || h.id==owner.id ||
                   h.hp<=0 || h.controlled() || distance(pos(owner),m.point)>16 || !inRange(h,m,14)) return;
                m.wardOwner=0;
                m.seals++;
                h.message=owner.message=(m.collector()?"Contract voided! ":"Sun seal broken! ")+m.seals+"/3";
            } else {
                int limit=switch(m.seals) {case 0 -> m.original*2/3; case 1 -> m.original/3; default -> 1;};
                if(m.hp-damage<=limit) {
                    if(!direct || h.hp<=0) return;
                    damage=m.hp-limit;
                    m.wardOwner=h.id;
                    m.wardEnd=now+m.wardTicks;
                    for(var ally:heroes.values()) if(distance(pos(ally),m.point)<22)
                        ally.message=m.collector() ? (ally==h?"Blood contract! An ally must strike Veyl.":"Strike Veyl to void the contract!") :
                                ally==h?"Sun seal! Another player must strike Kharoz.":"Strike Kharoz to break the sun seal!";
                }
            }
        }
        if(m.prisonTicks>0) {
            if(m.prisoner!=0) {
                var trapped=heroes.get(m.prisoner);
                if(!direct || now<m.prisonEnd-m.prisonTicks+50 || now>=m.prisonEnd || trapped==null || trapped.hp<=0 ||
                        h.id==m.prisoner || h.hp<=0 || h.controlled()) return;
                trapped.take("bone_prison");
                trapped.message="Bone prison shattered!";
                m.prisoner=0;
                m.seals++;
                if(m.seals<3) return;
            } else if(m.seals<3) {
                int threshold=switch(m.seals) {case 0 -> m.original*2/3; case 1 -> m.original/3; default -> 1;};
                if(m.hp-damage<=threshold) {
                    damage=m.hp-threshold;
                    m.prisoner=h.id;
                    m.prisonEnd=now+m.prisonTicks;
                    cancel(h);
                    world.stop(h.id,now);
                    apply(h,"bone_prison",m.innateTier,1,1,-m.id,m.prisonTicks);
                    h.message="Bone prison! An ally must strike Ossivar.";
                    for(var ally:heroes.values()) if(ally!=h && distance(pos(ally),m.point)<22)
                        ally.message="Strike Ossivar to free your ally!";
                }
            }
        }
        int dealt=Math.min(m.hp,damage);
        m.hp-=dealt;
        h.heal(Math.round(dealt*.05f*h.count("lifesteal")));
        event("hit",h.id,m.id,"",dealt);
        if(m.hp!=0 || !population.died(m.id,now)) return;
        event("death",h.id,m.id,m.species,0);
        for(var player:heroes.values()) if(player.target==m.id) cancel(player);
        try {
            h.bag.defeat(m.species,m.point,anchor(m));
            h.loot=true;
        } catch(java.sql.SQLException | IllegalArgumentException e) {
            h.message="Could not save loot";
            e.printStackTrace();
        }
    }

    void duelHit(Hero source,Hero h,int damage,boolean piercing) {
        if(!source.active() || source.opponent!=h.id) return;
        int loss=piercing?Math.min(h.hp,damage):mitigate(h,damage,-source.id);
        h.hp-=loss;
        h.rest=now+500;
        source.heal(Math.round(loss*.05f*source.count("lifesteal")));
        event("duel_hit",source.id,h.id,"",loss);
        if(h.hp==0) endDuel(h,true);
    }

    int mitigate(Hero h,int damage,int from) {
        int armor=(int)Math.round(h.stat("defense")*(1+.01*h.stat("defense_percent")+.05*h.count("iron_will")));
        armor+=6*h.count("kite_guard")+10*h.count("tower_wall");
        armor=Math.max(0,armor-3*h.count("guard_cut")-10*h.count("torn_guard")-15*h.count("shattered_defense"));
        var block=h.effects.remove("timed_block");
        if(block!=null) {
            damage=(int)Math.round(damage*(.38-block.tier*.03));
            buff(h,"counter_strike",block.tier,1,1);
            event("block",h.id,from,"round_bash",block.tier);
        }
        var revenge=h.effects.get("revenge_stack");
        if(revenge!=null) buff(h,"revenge_stack",revenge.tier,2,50);
        for(String key:List.of("tower_bubble","patch_up_shield","guardian_shield","bulwark_shield")) {
            var shield=h.effects.get(key);
            if(shield==null || shield.count<=0 || damage==0) continue;
            int absorbed=Math.min(shield.count,damage);
            damage-=absorbed;
            shield.count-=absorbed;
            shield.absorbed+=absorbed;
            event("block",h.id,from,key,shield.tier);
        }
        // Legacy DamagePipeline consumes shields before percentage mitigation.
        return damage==0?0:Math.min(h.hp,Math.max(1,damage*100/(100+armor)));
    }

    void incoming(Mob m,Hero h) {
        incoming(m,h,1);
    }

    void incoming(Mob m,Hero h,int shares) {
        int power=m.nova?Math.max(1,m.novaPower/shares):m.power;
        if(!m.pending.isEmpty()) {
            var row=BOOK.getAsJsonObject(m.pending);
            int t=tier(m.pending);
            power=value(row,"base_power")+(int)(m.attack*row.get("attack_power_multiplier").getAsDouble()
                    +m.magic*row.get("skill_power_multiplier").getAsDouble());
            switch(base(m.pending)) {
                case "kindle","firebolt" -> apply(h,"burn",t,(m.pending.equals(m.basic)?1:2)+(t-1)/2,5,-m.id,400);
                case "curse" -> { apply(h,"curse_dot",t,2+t*2,14,-m.id,0); power=0; }
                case "life_fracture" -> {
                    apply(h,"life_decay",t,1,10,-m.id,0);
                    h.max=(int)Math.round(h.original*(1-.08*h.count("life_decay")));
                    h.hp=Math.min(h.hp,h.max);
                }
                case "auto_attack_s_staff" -> apply(h,"chilled",t,1,1,-m.id,0);
                case "dstaff_entangling_roots" -> apply(h,h.take("chilled")>0?"nature_root":"chilled",t,1,1,-m.id,0);
                case "auto_attack_great_bow" -> apply(m,"trained_shot",t,1,5,-m.id,0);
                case "gbow_confident_shot" -> power+=(t+1)*m.take("trained_shot");
                case "auto_attack_recurve_bow" -> apply(h,"disrupt",t,1,3,-m.id,0);
                case "rbow_silencing_arrow" -> {
                    if(h.take("disrupt")>0 || h.cast!=null) {
                        if(h.count("interrupt_guard")==0) interrupt(h);
                        apply(h,"silenced",t,1,1,-m.id,0);
                    }
                }
                case "aspis_shield_slam" -> apply(h,"aspis_stun",t,1,1,-m.id,100);
                case "auto_attack_trident" -> apply(h,"trident_slow",t,1,1,-m.id,0);
                case "auto_attack_long_spear" -> apply(h,"spear_slow",t,1,1,-m.id,0);
                case "impale" -> apply(h,"impale_slow",t,1,1,-m.id,0);
                case "harvest" -> m.heal(h.hp*5<h.max*2?50:30);
                case "reaping_edge" -> { if(h.hp*2<h.max) m.heal(power/10); }
                case "auto_attack_longsword" -> apply(m,"measured_swing",t,1,3,-m.id,0);
                case "execute" -> { if(m.take("measured_swing")==3) power+=5*t; if(h.hp*5<h.max*2) power+=5*t; }
                case "waraxe_blood_rush" -> apply(m,"blood_rush",t,1,1,-m.id,0);
                case "flurry" -> apply(m,"flow",t,1,1,-m.id,0);
                case "poisoned_cut" -> apply(h,"poison_stack",t,t+1,7,-m.id,0);
                case "auto_attack_scimitar" -> apply(h,"bleed",t,t,10,-m.id,0);
                case "gouge" -> apply(h,"deep_wound",t,1,1,-m.id,0);
                case "guard_cut" -> apply(h,"guard_cut",t,1,10,-m.id,0);
                case "rend" -> { int n=h.take("guard_cut"); if(n>0) apply(h,"torn_guard",t,n,10,-m.id,0); }
                case "shatter" -> apply(h,"shattered_defense",t,1,1,-m.id,0);
                case "rattle" -> apply(h,"rattled",t,1,1,-m.id,0);
                case "bonk" -> {
                    if(h.take("rattled")>0 || h.cast!=null) apply(h,"bonk_stun",t,1,1,-m.id,t*100L);
                    if(h.cast!=null && h.count("interrupt_guard")==0) {
                        interrupt(h);
                        apply(h,"silenced",t,1,1,-m.id,0);
                    }
                }
            }
        }
        int loss=mitigate(h,power,m.id);
        // The chain collects actual damage. Active contracts freeze health at their threshold.
        if(m.collector() && !m.nova && m.wardOwner==0 && loss>0)
            m.hp=Math.min(m.max,m.hp+loss/2);
        if(!m.onHit.isEmpty() && loss>0 && loss<h.hp)
            apply(h,m.onHit,m.innateTier,m.stacks,7,-m.id,0);
        monsterDamage(m.id,h,loss);
    }

    void monsterDamage(int monsterId,Hero h,int loss) {
        h.hp-=loss;
        h.rest=now+500;
        event("hurt",monsterId,h.id,"",loss);
        if(h.hp==0) {
            h.max=h.original;
            cancel(h);
            h.effects.clear();
            h.disruption.clear();
            endDuel(h,false);
            h.revive=now+300;
            world.stop(h.id,now);
            event("down",monsterId,h.id,"",0);
        }
    }

    void effects(Unit u) {
        u.disruption.values().removeIf(mark->mark.end<=now);
        for(var it=u.effects.entrySet().iterator();it.hasNext();) {
            var entry=it.next();
            String key=entry.getKey();
            var e=entry.getValue();
            if(e.next<=now && e.next<=e.end) {
                e.next+=period(key);
                Hero source=heroes.get(e.source);
                int n=e.count;
                int damage=switch(key) {
                    case "burn" -> 2*n;
                    case "bleed" -> (1+n)*(u.count("deep_wound")>0?2:1);
                    case "poison_stack" -> e.count--;
                    case "curse_dot" -> n+(source==null?0:Math.round(source.stat("attack_power")*.05f*(e.tier+1)));
                    default -> 0;
                };
                if(damage>0 && source!=null && u instanceof Mob m) hit(source,m,damage,false);
                if(damage>0 && e.source<0 && u instanceof Hero h) {
                    monsterDamage(-e.source,h,Math.min(h.hp,damage));
                    if(h.hp==0) return;
                }
                if(damage>0 && source!=null && u instanceof Hero h) {
                    duelHit(source,h,damage,true);
                    if(!h.active()) return;
                }
                if(key.equals("touch_of_nature")) u.heal(5*n);
                if(key.equals("druid_regen")) u.heal(6);
                if(key.equals("ramp_run")) e.count=Math.min(12,n+1);
            }
            if((e.end>0 && e.end<=now) || e.count<=0) {
                if(key.equals("life_decay")) u.max=u.original;
                if(key.equals("bulwark_shield")) u.heal(Math.round(.3f*e.absorbed));
                it.remove();
            }
        }
    }

    static int slow(Unit u) {
        return 20*u.count("impale_slow")+10*u.count("chilled")+18*u.count("trident_slow")+6*u.count("spear_slow");
    }

    void turn(Mob m) {
        if(m.wardOwner!=0) {
            var owner=heroes.get(m.wardOwner);
            if(now>=m.wardEnd || owner==null || owner.hp<=0 || distance(pos(owner),m.point)>16) {
                m.wardOwner=m.seals=0;
                m.hp=m.original;
                m.effects.clear();
                if(owner!=null) owner.message=m.collector()?"Veyl collected the debt.":"The eclipse restored Kharoz.";
            }
        }
        if(m.wardTicks>0 && m.hp==m.original) m.seals=0;
        if(m.prisoner!=0) {
            var trapped=heroes.get(m.prisoner);
            if(now>=m.prisonEnd || trapped==null || trapped.hp<=0 || trapped.count("bone_prison")==0) {
                if(trapped!=null) {
                    trapped.take("bone_prison");
                    trapped.message="The prison held. Ossivar regenerated!";
                }
                m.hp=m.max=m.original;
                m.seals=m.prisoner=0;
                m.effects.clear();
            }
        }
        if(m.prisonTicks>0 && m.hp==m.original) m.seals=0;
        effects(m);
        if(m.hp<=0) return;
        boolean stunned=m.count("bonk_stun")+m.count("aspis_stun")>0;
        if(stunned) m.impact=0;
        var victim=heroes.get(m.impact>0?m.victim:m.target);
        boolean close=victim!=null && victim.hp>0 && victim.count("stealth")==0 && inRange(victim,m,m.reach);
        if(m.impact>0 && now>=m.impact) {
            if(m.nova) {
                events.add(List.of("monster_impact",m.id,m.victim,m.castKey(),m.impact));
                var affected=heroes.values().stream().filter(h->h.hp>0 && inRange(h,m,m.novaRadius)).toList();
                for(var h:affected) incoming(m,h,m.collector()?affected.size():1);
            } else if(!m.areaEvent.isEmpty()) {
                // Committed ground attack. Dodging the circle saves only the player who left.
                events.add(List.of(m.areaEvent,m.id,m.victim,m.species,m.impact));
                for(var h:heroes.values())
                    if(h.hp>0 && inRange(h,m,m.reach)) incoming(m,h);
            } else if(close && m.target==m.victim) {
                // A direct hit has a cast timestamp. Periodic damage has no attack animation.
                events.add(List.of("monster_impact",m.id,m.victim,m.species,m.impact));
                incoming(m,victim);
            }
            m.impact=0;
        } else if(close && !stunned && m.impact==0 && now>=m.nextAttack &&
                !(m.count("silenced")>0 && m.reach>2)) {
            m.victim=victim.id;
            boolean enraged=m.hp*2<=m.original;
            int delay=enraged && m.enragedDelay>0?m.enragedDelay:m.delay;
            int interval=enraged && m.enragedInterval>0?m.enragedInterval:m.interval;
            int speed=m.speed+30*m.count("flow")+20*m.count("blood_rush");
            m.nova=m.novaRadius>0 && ++m.casts%2==0;
            if(m.nova) delay+=45;
            m.pending=m.basic;
            if(m.count("silenced")==0) for(String action:m.skills) {
                var row=BOOK.getAsJsonObject(action);
                if(now<m.cooldowns.getOrDefault(action,0L)) continue;
                if(!inRange(victim,m,Math.min(m.reach,value(row,"trigger_range")))) continue;
                m.pending=action;
                m.cooldowns.put(action,now+(long)value(row,"cooldown_ms")*Math.max(10,100-m.reduction)/1000);
                break;
            }
            // Authored 3D poses have a contact time independent of the item animation.
            if(delay==0) {
                var row=BOOK.getAsJsonObject(m.pending);
                delay=(value(row,"cast_time_ms")+value(row,"execution_time_ms"))/10;
            }
            delay=Math.max(5,delay*100/speed);
            // Advertise the first combat step that can actually resolve this hit.
            delay=Math.ceilDiv(delay,STEP_TICKS)*STEP_TICKS;
            if(interval==0) interval=m.pending.equals(m.basic)?150:250;
            interval=Math.max(delay+5,interval*100/speed);
            m.windupStart=now;
            m.impact=now+delay;
            m.nextAttack=now+interval;
            event("swing",m.id,victim.id,m.castKey(),delay);
        }
        boolean hold=stunned || m.impact>0 || m.count("nature_root")>0;
        if(m.target!=0 || m.hp==m.max) m.nextHeal=now+500;
        else if(now>=m.nextHeal) { m.heal(m.regen); m.nextHeal=now+100; }
        population.control(m.id,hold?now+6:0,100+m.moveBonus-slow(m));
    }

    void turn(Hero h) {
        if(h.hp<=0) {
            if(now>=h.revive) {
                world.revive(h.id);
                h.hp=h.max;
                event("revive",h.id,0,"",0);
            }
            return;
        }
        if(h.opponent!=0 && (h.active()?distance(h.duelStart,pos(h))>30:now>=h.expires)) endDuel(h,false);
        effects(h);
        if(h.hp<=0) return;
        if(h.work!=null) gathering.advance(this,h);
        if(h.rooted()) world.stop(h.id,now);
        if(h.controlled()) {
            interrupt(h);
            if(h.cast==null) return;
        }
        if(world.snapshot(h.id).owner()==MovementOwner.FORCED) return;
        world.speed(h.id,100+h.stat("move_speed_percent")+50*h.count("run_away")+5*h.count("ramp_run")
                +h.count("verdant_skill_speed_t1")-20*h.count("lunge_recovery")-slow(h));
        if(h.cast!=null) {
            if(now>=h.cast.end) {
                finish(h);
                int slot=h.queued;
                h.queued=0;
                if(slot>0) use(h,slot);
            }
            return;
        }
        if(h.target==0) {
            if(now>=h.rest) { h.heal(9+h.stat("base_regen")); h.rest=now+100; }
            return;
        }
        var m=victim(h,h.target);
        if(m==null || m.hp==0 || m.count("stealth")>0 || distance(pos(h),location(m))>30) { cancel(h); return; }
        if(inRange(h,m,value(BOOK.getAsJsonObject(h.action(0)),"trigger_range"))) {
            if(world.snapshot(h.id).moving()) world.stop(h.id,now);
            use(h,0);
        } else if(!h.rooted() && now>=h.route) {
            h.route=now+40;
            if(!world.chase(h.id,anchor(m),now)) { cancel(h); h.message="No clear approach"; }
        }
    }

    void step(long tick) {
        now=tick;
        gathering.respawn(now);
        var live=new HashSet<Integer>();
        if(population!=null) for(var v:population.snapshot()) {
            var m=mobs.computeIfAbsent(v.id(),k->new Mob(v));
            if(m.point==null) population.attackRange(m.id,m.reach);
            m.point=v.position();
            m.target=v.target();
            live.add(v.id());
        }
        mobs.keySet().retainAll(live);
        for(var h:heroes.values()) turn(h);
        for(var m:mobs.values()) if(m.hp>0) turn(m);
    }

    record Windup(String key,int victim,long start,long end,double reach) {}
    record Status(int hp,int max,int target,Map<String,Effect> effects,Cast cast,Windup windup) {}
    record Frame(long tick,List<Gathering.State> resources,Map<Integer,Status> heroes,Map<Integer,Status> monsters,List<Object> events,
                 Map<String,Long> cooldowns,long gcd,String message,int opponent,boolean invited,boolean duel,String opponentName) {}
    Map<String,Effect> visible(Unit u,Hero viewer) {
        if(!u.disruption.containsKey(viewer.id) && !(u instanceof Mob m && m.wardOwner!=0)) return u.effects;
        var result=new TreeMap<>(u.effects);
        if(u.disruption.containsKey(viewer.id)) result.put("disrupt",u.disruption.get(viewer.id));
        if(u instanceof Mob m && m.wardOwner!=0) {
            var ward=new Effect();
            ward.source=m.wardOwner;
            ward.end=m.wardEnd;
            ward.count=3-m.seals;
            result.put(m.collector()?"blood_contract":"sun_seal",ward);
        }
        return result;
    }

    Frame frame(Hero viewer) {
        var people=new TreeMap<Integer,Status>();
        var enemies=new TreeMap<Integer,Status>();
        for(var h:heroes.values()) people.put(h.id,new Status(h.hp,h.max,h.target,visible(h,viewer),h.cast,null));
        for(var m:mobs.values()) if(m.impact>now || !m.basic.isEmpty() || m.hp!=m.original || !m.effects.isEmpty() || m.disruption.containsKey(viewer.id))
            enemies.put(m.id,new Status(m.hp,m.max,m.target,visible(m,viewer),null,
                    m.hp>0 && m.impact>now ? new Windup(m.castKey(),
                            m.victim,m.windupStart,m.impact,(m.nova?m.novaRadius:m.reach)+m.radius) : null));
        var timers=new TreeMap<String,Long>();
        for(int i=1;i<SLOTS.length;i++) {
            var item=viewer.worn.get(SLOTS[i]);
            if(item==null) continue;
            long end=viewer.cooldown.getOrDefault(item.uid(),0L);
            if(end>now && !viewer.action(i).isEmpty()) timers.put(viewer.action(i),end);
        }
        var result=new Frame(now,gathering.snapshot(),people,enemies,events,timers,viewer.gcd,viewer.message,viewer.opponent,viewer.invited,viewer.active(),heroes.containsKey(viewer.opponent)?heroes.get(viewer.opponent).name:"");
        viewer.message="";
        return result;
    }
}
