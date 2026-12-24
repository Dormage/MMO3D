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
        for(String area:List.of("town","island","graveyard","desert","wetlands","ruins2","sobioor","dragon_lair"))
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
        transient long order;
    }
    record SourceEffect(String key,int source) {}
    // Legacy effects.yml entries tagged debuff without hard_control.
    static final Set<String> SOFT_DEBUFFS=Set.of("guard_cut","torn_guard","bleed","deep_wound",
            "shattered_defense","rattled","impale_slow","lunge_slow","crystal_shatter",
            "crystal_shatter_empowered","chilled","aimed_slow","piercing_slow","wall_slow",
            "exposed","heel_crush","boot_charge","brookglass_step","ironroot_bind","poison_stack",
            "trident_slow","spear_slow","damage_weakened","curse_dot","life_decay","burn",
            "bow_slow_stack","disrupt");
    static final List<String> SHIELDS=List.of("tower_bubble","patch_up_shield","guardian_shield","bulwark_shield");
    static class Unit {
        int id,hp,max,original;
        long impact,effectSequence;
        double radius=.4;
        long nextAttack;
        final Map<String,Effect> effects=new TreeMap<>();
        final Map<SourceEffect,Effect> sourced=new LinkedHashMap<>();
        final Map<Integer,Effect> disruption=new HashMap<>();
        void clearEffects() { effects.clear(); sourced.clear(); disruption.clear(); }
        int sourceId() { return this instanceof Mob ? -id : id; }
        int disruptStacks() {
            int stacks=0;
            for(var mark:disruption.values()) stacks+=mark.count;
            return stacks;
        }
        void consumeDisrupt() { disruption.values().removeIf(mark->--mark.count<=0); }
        int count(String k) {
            if(perSource(k)) {
                int total=0;
                for(var entry:sourced.entrySet()) if(entry.getKey().key.equals(k)) total+=entry.getValue().count;
                return total;
            }
            var e=effects.get(k);
            return e==null?0:e.count;
        }
        int take(String k) {
            int n=count(k);
            if(perSource(k)) sourced.keySet().removeIf(mark->mark.key.equals(k));
            else effects.remove(k);
            return n;
        }
        void updateMaximum() {
            max=Math.max(1,original*Math.max(0,100-8*count("life_decay"))/100);
            hp=Math.min(hp,max);
        }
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
        int inspected,target,dx,dz=1,opponent,pendingSkill;
        boolean manual,hasHeading;
        long executionAt, headingTick;
        boolean committed;
        boolean executing(long tick) { return cast!=null && tick>=executionAt; }
        String name="";
        boolean invited;
        long expires;
        Social.Party party;
        long engagedUntil;
        boolean aggressive;
        final Map<Integer,Long> foes=new HashMap<>();
        int combat(long tick) { return tick>=engagedUntil ? 0 : aggressive ? 2 : 1; }
        void engage(int foe,boolean attack,long tick) {
            aggressive=attack || combat(tick)==2;
            engagedUntil=tick+(aggressive?1500:1000);
            foes.put(foe,engagedUntil);
        }
        void disengage() { engagedUntil=0; foes.clear(); }
        Point duelStart;
        long duelReady;
        boolean active() { return duelStart!=null; }
        boolean controlled() { return count("bone_prison")+count("bonk_stun")+count("aspis_stun")>0; }
        boolean rooted() { return controlled() || count("nature_root")>0; }
        long gcd,revive,route,rest,nextStride;
        Cast cast;
        String message="";
        boolean loot;
        Hero(int id,InventoryService bag) {
            this.id=id;
            this.bag=bag;
            equip(0);
            hp=max;
        }
        record Saved(int hp,long revive,long gcd,long nextAttack,Map<Long,Long> cooldown,long engagedUntil,boolean aggressive) {}
        String save(long now) {
            long offset=System.currentTimeMillis()/10-now;
            var deadlines=new TreeMap<Long,Long>();
            cooldown.forEach((uid,end)->{ if(end>now) deadlines.put(uid,end+offset); });
            return JSON.toJson(new Saved(hp,hp==0?revive+offset:0,gcd>now?gcd+offset:0,
                    nextAttack>now?nextAttack+offset:0,deadlines,engagedUntil>now?engagedUntil+offset:0,aggressive));
        }
        void restore(String data,long now) {
            if(data==null) return;
            var saved=JSON.fromJson(data,Saved.class);
            long offset=System.currentTimeMillis()/10-now;
            engagedUntil=saved.engagedUntil-offset;
            aggressive=saved.aggressive;
            hp=Math.clamp(saved.hp,0,max);
            revive=saved.revive-offset;
            gcd=saved.gcd-offset;
            nextAttack=saved.nextAttack-offset;
            saved.cooldown.forEach((uid,end)->{ if(end-offset>now) cooldown.put(uid,end-offset); });
        }
        int stat(String k) { return stats.getOrDefault(k,0); }
        int attackPower() {
            int base=(int)Math.round(stat("attack_power")*(1+.01*stat("attack_power_percent")));
            return (base+2*count("revenge_stack")+3*count("confident_shot"))*(100+5*count("focus_attack_power"))/100;
        }
        int skillPower() {
            return stat("skill_power")*Math.max(0,100+5*count("focus_skill_power")-5*disruptStacks())/100;
        }
        boolean ring(String key) {
            var left=worn.get("ring");
            var right=worn.get("ring2");
            return left!=null && left.key().equals(key) || right!=null && right.key().equals(key);
        }
        int necklaceSpeed(String family) {
            var n=worn.get("neck");
            return n!=null && n.key().equals(family+"_amulet") ? 5*count(family+"_skill_speed_t"+n.tier()) : 0;
        }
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
            if(!Objects.equals(latest.get("neck"),worn.get("neck")))
                effects.keySet().removeIf(k->k.startsWith("veilstitch_skill_speed_t") || k.startsWith("verdant_skill_speed_t"));
            worn=latest;
            original=stat("max_hp");
            updateMaximum();
        }
        int speed() {
            return Math.max(10,100+stat("combat_speed_percent")+30*count("flow")+5*count("trained_shot")+5*count("hunters_speed")+necklaceSpeed("veilstitch"));
        }
        long adjusted(int ms) { return Math.max(0,ms*10L/speed()); }
        long cooldown(int ms) { return ms*Math.max(10,100+15*count("rattled")-stat("cooldown_reduction_percent")-5*count("cooldown_focus"))/1000L; }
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
        int defense,attack=10,skillPower=10,speed=100,reduction;
        long windupStart;
        String basic="",skill="",pending="";
        final List<String> skills=new ArrayList<>();
        final Map<String,Long> cooldowns=new HashMap<>();
        int moveBonus,regen,enragedDelay,enragedInterval,stacks,innateTier;
        long nextHeal, prisonTicks, prisonEnd;
        int prisoner, seals;
        int wardTicks, wardOwner, novaRadius, novaPower, novaDelay, casts;
        long wardEnd;
        boolean nova;
        boolean collector() { return species.equals("veyl"); }
        String sealName() { return MODELS.get(species).get("name").getAsString().split(",",2)[0]; }
        String castKey() {
            if(nova && species.equals("eclipse_seraph")) return "crown_of_totality";
            if(nova && species.equals("ossivar")) return "bone_cathedral";
            if(nova && species.equals("prismarch")) return "faultline_crown";
            if(nova && species.equals("rimefang")) return "winters_maw";
            if(nova && species.equals("azure_dragon")) return "tempest_break";
            return nova ? (collector()?"shared_tithe":"eclipse_nova") : pending.isEmpty()?innate:pending; }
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
            skillPower+=stats.getOrDefault("skill_power",0);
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
            novaDelay=value(timing,"nova_windup_ms")/10;
            prisonTicks=value(timing,"bone_prison_ms")/10;
            power=value(timing,"base_power")+skillPower;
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
    final DragonRaid raid;
    long now;
    Battle(World world,String region,MonsterPopulation population) {
        this.world=world;
        this.region=region;
        this.population=population;
        raid=population!=null || region.equals("dragon_lair")?new DragonRaid(this):null;
        gathering=new Gathering(world,region,new Random());
    }
    Point pos(Hero h) { return world.snapshot(h.id).position(); }
    void challenge(Hero h,int id) {
        var opponent=heroes.get(id);
        if(h.hp<=0 || h.controlled() || h.opponent!=0 || opponent==null || opponent==h ||
                opponent.hp<=0 || opponent.opponent!=0) { h.message="Duel unavailable"; return; }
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
            if(other!=null) other.message=yes?"Duel unavailable":"Duel invitation declined";
            return;
        }
        h.invited=false;
        for(var player:List.of(h,other)) {
            cancel(player);
            player.duelStart=pos(player);
            player.duelReady=now+300;
            player.message="";
        }
        for(var player:List.of(h,other)) {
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
                player.clearEffects();
                player.disengage();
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
            player.duelReady=0;
            player.message=defeat?(player==h?"Duel lost":"Duel won"):"Duel ended";
        }
    }

    // Memento Mori was the only authored PvP rectangle, spanning its whole map.
    boolean openPvp() { return region.equals("graveyard") || region.equals("arena"); }

    boolean hostile(Hero a,Hero b) {
        if(a==null || b==null || a==b || heroes.get(a.id)!=a || heroes.get(b.id)!=b) return false;
        if(a.active() || b.active())
            return a.active() && b.active() && a.opponent==b.id && b.opponent==a.id;
        return openPvp() && (a.party==null || a.party!=b.party);
    }

    Unit inspectable(Hero h,int id) {
        Unit u=id<0?heroes.get(-id):mobs.get(id);
        return u!=null && u!=h && u.hp>0 && u.count("stealth")==0 && distance(pos(h),location(u))<=30 ? u:null;
    }

    void inspect(Hero h,int id) {
        if(h.hp<=0 || h.executing(now)) return;
        if(id!=0 && inspectable(h,id)==null) { h.message="Target unavailable"; return; }
        cancel(h);
        h.inspected=id;
    }

    Unit victim(Hero h,int id) {
        if(id<0) return hostile(h,heroes.get(-id))?heroes.get(-id):null;
        return mobs.get(id);
    }
    Point location(Unit m) { return m instanceof Hero h?pos(h):((Mob)m).point; }
    Point anchor(Unit m) {
        if(m instanceof Hero h) return world.anchor(h.id);
        var map=world.map(region);
        return map.point(map.nearest(location(m),750,500));
    }
    boolean inRange(Hero h,Unit m,double range) {
        return m!=null && m.hp>0 && m.count("stealth")==0 && distance(pos(h),location(m))<=range+m.radius &&
                world.clear(region,world.anchor(h.id),anchor(m));
    }
    void apply(Unit u,String key,int tier,int count,int cap,int source,long duration) {
        if(u instanceof Mob dragon && dragon.species.equals("black_dragon") &&
                (key.endsWith("_stun") || key.equals("silenced") || key.equals("nature_root"))) return;
        if(u instanceof Hero h && (key.endsWith("_stun") || key.equals("nature_root"))) {
            if(h.count("interrupt_guard")>0) return;
            if(h.take("iron_will_cc_guard")>0)
                duration=Math.max(1,(duration>0?duration:value(BOOK.getAsJsonObject(key),"duration_ms")/10)/2);
            world.stop(h.id,now);
            if(key.endsWith("_stun")) interrupt(h);
        }
        // Each caster owns a separate stack count and tick clock.
        Effect e;
        if(perSource(key)) {
            var dot=new SourceEffect(key,source);
            e=u.sourced.get(dot);
            if(e==null || e.end<=now) u.sourced.put(dot,e=new Effect());
        } else e=u.effects.computeIfAbsent(key,k->new Effect());
        if(e.order==0) e.order=++u.effectSequence;
        e.count=Math.min(cap,count+e.count);
        e.source=source;
        e.tier=tier;
        e.end=now+(duration>0?duration:value(BOOK.getAsJsonObject(key),"duration_ms")/10);
        if(key.equals("poison_stack")) e.end=(e.next==0?now+100:e.next)+(e.count-1)*100L;
        // The 2D catalog uses duration zero for an untimed combo marker.
        if(e.end==now) e.end=0;
        if(e.next==0) e.next=now+period(key);
    }
    static boolean perSource(String key) {
        return switch(key) {
            case "curse_dot","bleed","burn","poison_stack","rattled","guard_cut","torn_guard",
                 "shattered_defense","life_decay" -> true;
            default -> false;
        };
    }
    static int period(String k) { return k.equals("curse_dot")?300:k.equals("ramp_run")?50:100; }
    void buff(Unit h,String key,int t,int count,int cap) { apply(h,key,t,count,cap,h.sourceId(),0); }
    void debuff(Unit h,Unit m,String key,int t,int count,int cap) { apply(m,key,t,count,cap,h.sourceId(),0); }
    void event(String kind,int from,int to,String key,int amount) {
        events.add(List.of(kind,from,to,key,amount));
    }
    void cancel(Hero h) {
        if(h.work!=null && h.work.worker==h.id) h.work.release();
        h.work=null;
        if(h.cast!=null) event("cancel",h.id,0,h.cast.key,0);
        h.cast=null;
        h.pendingSkill=0;
        h.inspected=0;
        h.target=0;
        if(world.snapshot(h.id).owner()==MovementOwner.COMBAT_CHASE) world.stop(h.id,now);
    }
    // A movement request only cancels a windup once navigation accepts it.
    // Keep the selected enemy, but manual input revokes automatic pursuit.
    boolean move(Hero h,WorldPosition goal,long tick) {
        now=tick;
        if(h.hp<=0 || h.rooted() || h.executing(tick)) return false;
        var start=pos(h);
        if(world.move(h.id,goal,tick)!=World.Result.ACCEPTED) return false;
        if(world.snapshot(h.id).moving()) {
            h.dx=goal.x()-start.x();
            h.dz=goal.y()-start.y();
            h.hasHeading=h.dx!=0 || h.dz!=0;
            h.headingTick=tick;
        }
        int target=h.target, inspected=h.inspected;
        cancel(h);
        h.inspected=inspected;
        h.target=target;
        h.manual=true;
        return true;
    }

    void interrupt(Hero h) {
        if(h.cast==null || h.count("interrupt_guard")>0) return;
        var item=h.worn.get(SLOTS[h.cast.slot]);
        if(h.executing(now)) {
            // A faster actor can interrupt on the exact tick the defender would commit.
            if(!h.committed) commit(h,h.cast,h.executionAt);
        } else h.cooldown.merge(item.uid(),now+h.cooldown(5000),Math::max);
        event("interrupted",h.id,0,h.cast.key,0);
        h.message="Interrupted";
        event("cancel",h.id,0,h.cast.key,0);
        h.cast=null;
    }

    void select(Hero h,int id) {
        if(h.hp<=0) return;
        if(h.executing(now) || world.snapshot(h.id).owner()==MovementOwner.FORCED) return;
        if(id==0) { cancel(h); return; }
        if(id<0 && inspectable(h,id)!=null && !hostile(h,heroes.get(-id))) {
            h.message=h.party!=null && h.party==heroes.get(-id).party ? "Party member" : openPvp() || h.active() ? "Player unavailable during a duel" : "Safe zone: press J to challenge this player";
            return;
        }
        Unit m=victim(h,id);
        if(m==null || m.hp<=0 || m.count("stealth")>0 || distance(pos(h),location(m))>30) { h.message="Target unavailable"; return; }
        if((h.target==id && !h.manual && h.pendingSkill==0) || h.controlled() || h.cast!=null) return;
        cancel(h);
        world.stop(h.id,now);
        h.take("stealth");
        h.target=id;
        h.manual=false;
        h.route=0;
    }
    static boolean targeted(String key) {
        return value(BOOK.getAsJsonObject(key),"trigger_range")>0;
    }
    // An inspect request can fail (e.g. the new target vanished in transit).
    // Never redirect a subsequent cast to the previous selection.
    boolean useOn(Hero h,int slot,int intended) {
        if(intended==0 || intended!=(h.inspected!=0?h.inspected:h.target)) {
            h.message="Target changed. Select again.";
            return false;
        }
        return use(h,slot);
    }
    boolean use(Hero h,int slot) {
        if(now<h.duelReady) return false;
        if(slot<0 || slot>=SLOTS.length || h.hp<=0 || h.controlled() ||
                world.snapshot(h.id).owner()==MovementOwner.FORCED) return false;
        if(slot>0 && h.count("silenced")>0) { h.message="Silenced"; return false; }
        if(h.executing(now)) { h.message="Action in progress"; return false; }
        String key=h.action(slot);
        if(!BOOK.has(key)) { h.message="Equip gear first"; return false; }
        var row=BOOK.getAsJsonObject(key);
        boolean basic=slot==0;
        if(now<h.gcd || (!basic && h.cooldown.getOrDefault(h.worn.get(SLOTS[slot]).uid(),0L)>now)) {
            if(!basic) h.message="Ability is not ready";
            return false;
        }
        if(basic && now<h.nextAttack) return false;
        long windup=h.adjusted(value(row,"cast_time_ms"));
        long execution=h.adjusted(value(row,"execution_time_ms"));
        if(h.cast!=null && (basic || windup+execution>0)) return false;
        if(h.rooted() && Set.of("shoes_blink","lboots_dash","kite_guarded_advance","waraxe_blood_rush").contains(base(key))) { h.message="Rooted"; return false; }
        boolean inspecting=targeted(key) && h.inspected!=0;
        int target=inspecting?h.inspected:h.target;
        Unit m=victim(h,target);
        if(inspecting && (m==null || inspectable(h,target)==null)) {
            h.message="Target cannot be attacked";
            return false;
        }
        int range=value(row,"trigger_range");
        if(targeted(key) && !inRange(h,m,range)) {
            if(!basic && m!=null && m.hp>0 && m.count("stealth")==0 && !h.rooted()
                    && distance(pos(h),location(m))<=30 && world.chase(h.id,anchor(m),now)) {
                h.target=target;
                h.inspected=0;
                h.pendingSkill=slot;
                h.manual=false;
                h.route=now+40;
                return true;
            } else if(!basic) h.message="Select a target in clear range";
            return false;
        }
        if(h.work!=null) cancel(h);
        if(inspecting) {
            h.target=target;
            h.inspected=0;
            h.manual=false;
        }
        h.pendingSkill=0;
        world.stop(h.id,now);
        h.take("stealth");
        long duration=windup+execution;
        var action=new Cast(slot,key,targeted(key)?h.target:0,now,now+duration);
        if(basic) h.nextAttack=now+h.adjusted(1500);
        if(windup==0) commit(h,action,now);
        event("cast",h.id,action.victim,key,(int)duration);
        if(duration==0) {
            // Instant gear can fire during a windup without replacing it.
            resolve(h,action);
        } else {
            h.cast=action;
            h.executionAt=now+windup;
            h.committed=windup==0;
        }
        return true;
    }

    void commit(Hero h,Cast action,long tick) {
        if(action.slot!=0) {
            long cd=h.cooldown(value(BOOK.getAsJsonObject(action.key),"cooldown_ms"));
            h.cooldown.put(h.worn.get(SLOTS[action.slot]).uid(),tick+cd);
        }
        h.gcd=tick+Math.max(1,h.cooldown(500));
    }

    void finish(Hero h) {
        Cast c=h.cast;
        h.cast=null;
        if(!h.committed) commit(h,c,h.executionAt);
        resolve(h,c);
    }

    void resolve(Hero h,Cast c) {
        Unit m=victim(h,c.victim);
        var row=BOOK.getAsJsonObject(c.key);
        int range=value(row,"resolve_range");
        if(!c.key.equals(h.action(c.slot)) || (targeted(c.key) && !inRange(h,m,range>0?range:10))) {
            event("cancel",h.id,0,c.key,0);
            return;
        }
        int t=tier(c.key);
        String id=base(c.key);
        if(id.equals("kite_guarded_advance") || id.equals("waraxe_blood_rush")) {
            if(id.equals("kite_guarded_advance")) m=victim(h,h.target);
            dash(h,m,id.equals("kite_guarded_advance")?3:10);
            if(id.equals("waraxe_blood_rush") && !inRange(h,m,2)) {
                event("cancel",h.id,0,c.key,0);
                h.message="Charge blocked";
                return;
            }
        }
        if(c.slot==1) weaponPassive(h);
        event("resolve",h.id,c.victim,c.key,0);
        if(c.victim!=0 && !id.equals("kite_guarded_advance")) strike(h,m,c,row);
        else self(h,id,t);
        if(c.slot!=0) h.consumeDisrupt();
    }

    // Only successful main-hand skills trigger cast passives in SkillExecutionEvent.
    void weaponPassive(Hero h) {
        var item=h.worn.get("neck");
        if(item==null) return;
        int tier=item.tier();
        switch(item.key()) {
            case "sunward_amulet" -> h.heal(h.skillPower()*(10+5*tier)/100);
            case "veilstitch_amulet","verdant_amulet" -> {
                String family=item.key().split("_")[0];
                buff(h,family+"_skill_speed_t"+tier,tier,tier+2,tier+2);
            }
            case "nullstone_amulet" -> {
                if(!purgeOne(h)) return;
            }
            default -> { return; }
        }
        event("accessory",h.id,0,item.key(),tier);
    }

    boolean purgeOne(Hero h) {
        // Recreate the 2D effect list's insertion order across the three stores.
        Effect first=null;
        for(var entry:h.effects.entrySet()) {
            String key=entry.getKey();
            if(!SOFT_DEBUFFS.contains(key) && !key.equals("lunge_recovery")) continue;
            if(first==null || entry.getValue().order<first.order) first=entry.getValue();
        }
        for(var effect:h.sourced.values())
            if(first==null || effect.order<first.order) first=effect;
        for(var effect:h.disruption.values())
            if(first==null || effect.order<first.order) first=effect;
        if(first==null) return false;
        if(h.sourced.values().remove(first)) h.updateMaximum();
        else if(!h.effects.values().remove(first)) h.disruption.values().remove(first);
        return true;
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
                buff(h,"tower_bubble",t,40+2*defense(h),1000);
                buff(h,"wall_slow",t,1,1);
                buff(h,"displacement_immune",t,1,1);
            }
            case "kite_guarded_advance" -> buff(h,"kite_guard",t,t,6);
            case "chood_focus" -> { buff(h,"focus_attack_power",t,n,8); buff(h,"focus_skill_power",t,n,8); }
            case "lhelmet_hunters_speed" -> buff(h,"hunters_speed",t,n,8);
            case "coif_cleanse" -> {
                // All per-source effects are soft debuffs. Hard control and
                // self penalties like Lunge Recovery survive a cleanse.
                h.sourced.clear();
                h.disruption.clear();
                h.effects.keySet().removeIf(SOFT_DEBUFFS::contains);
                h.updateMaximum();
            }
            case "phelmet_iron_will" -> { buff(h,"iron_will",t,n,8); buff(h,"iron_will_cc_guard",t,1,1); }
            case "robe_time_skip" -> {
                for(String slot:SLOTS) if(!slot.equals("chest") && h.worn.containsKey(slot))
                    h.cooldown.remove(h.worn.get(slot).uid());
            }
            case "tunic_vanish" -> { cancel(h); buff(h,"stealth",t,1,1); }
            case "mail_hauberk_revenge" -> buff(h,"revenge_stack",t,n,50);
            case "plate_chestplate_guardian" -> {
                buff(h,"guardian_shield",t,20+5*t+defense(h)*(12+3*t)/10,1000);
                buff(h,"interrupt_guard",t,1,1);
            }
            case "pants_haste" -> { buff(h,"touch_of_nature",t,n,50); buff(h,"cooldown_focus",t,n,8); }
            case "life_charge" -> buff(h,"lifesteal",t,n,8);
            case "leggings_kick" -> { h.heal(20+10*t); buff(h,"patch_up_shield",t,20+10*t,1000); }
            case "pleggings_brace" -> buff(h,"bulwark_shield",t,56+24*t,1000);
            case "shoes_blink" -> { dash(h,null,4); buff(h,"blink_focus",t,1,1); }
            case "lboots_dash" -> dash(h,null,3);
            case "mboots_run_away" -> buff(h,"run_away",t,1,1);
            case "pboots_charge" -> buff(h,"ramp_run",t,1,12);
        }
    }

    void knockback(Unit target,Point from) {
        if(target.count("displacement_immune")>0 || target instanceof Mob boss && boss.species.equals("black_dragon")) return;
        boolean moved=target instanceof Mob ? population.push(target.id,from,now) : world.push(target.id,from,now);
        if(moved) target.take("nature_root");
    }

    void strike(Hero h,Unit m,Cast c,JsonObject row) {
        int t=tier(c.key);
        boolean basic=c.slot==0;
        String id=base(c.key);
        int attack=h.attackPower();
        int skillPower=h.skillPower();
        double power=value(row,"base_power")+attack*row.get("attack_power_multiplier").getAsDouble()
                +skillPower*row.get("skill_power_multiplier").getAsDouble();
        if(m instanceof Mob) population.retaliate(m.id,h.id);
        double fraction=(double)m.hp/m.max;
        boolean shielded=id.equals("shatter") && shielded(m);
        int amount=weaponPower(h,m,id,t,basic,power);
        if(amount==0) return;
        // The legacy pipeline adds outgoing percentages to the first damage
        // request only. Stormglass uses that request's unmodified base.
        int raw=amount;
        Effect counter=h.effects.remove("counter_strike");
        int bonusPercent=counter==null?0:180+20*counter.tier;
        if(!basic && h.take("blink_focus")>0) bonusPercent+=20;
        boolean duel=h.active();
        for(int i=0;i<hits(id) && m.hp>0;i++) {
            amount=i==0?raw*(100+bonusPercent)/100:raw;
            if(m instanceof Mob monster) {
                int defense=Math.max(0,monster.defense-3*m.count("guard_cut")-10*m.count("torn_guard")-15*m.count("shattered_defense"));
                hit(h,monster,id.equals("lunge")?amount:Math.max(1,amount*100/(100+defense)));
            } else if(hostile(h,(Hero)m)) duelHit(h,(Hero)m,amount,id.equals("lunge"));
            if(duel && !h.active()) return;
        }
        // Stormglass is one direct bonus per attack, including multi-hit Trident.
        int percent=basic?h.neck("stormglass_amulet"):0;
        if(percent>0 && m.hp>0 && (m instanceof Mob || hostile(h,(Hero)m))) {
            int bonus=(raw*percent+99)/100;
            event("accessory",h.id,c.victim,"stormglass_amulet",h.worn.get("neck").tier());
            if(m instanceof Mob monster) hit(h,monster,bonus,false,false);
            else duelHit(h,(Hero)m,bonus,true,false);
            if(duel && !h.active()) return;
        }
        if(!shielded && m.hp>0 && (!(m instanceof Hero) || hostile(h,(Hero)m))) afterHit(h,m,id,t,fraction);
    }

    static boolean shielded(Unit m) { return SHIELDS.stream().anyMatch(k->m.count(k)>0); }

    static int hits(String id) { return id.equals("impale") || id.equals("auto_attack_trident")?3:1; }

    // Changes to the target's defense and maximum health affect subsequent hits.
    void afterHit(Unit h,Unit m,String id,int t,double fraction) {
        switch(id) {
            case "auto_attack_longsword" -> {
                apply(h,"measured_swing",t,1,3,h.sourceId(),0);
                if(h.count("measured_swing")==3) {
                    h.take("measured_swing");
                    buff(h,"execution_window",t,1,1);
                }
            }
            case "auto_attack_great_bow" -> buff(h,"trained_shot",t,1,5);
            case "gbow_confident_shot" -> {
                int trained=h.take("trained_shot");
                if(trained>0) buff(h,"confident_shot",t,trained,Integer.MAX_VALUE);
            }
            case "reaping_edge" -> { if(fraction<.5) h.heal(10); }
            case "harvest" -> h.heal(fraction<.4?50:30);
            case "flurry" -> {
                // UnrollPoisonStacksEvent resolves each remaining tick independently.
                var poison=m.sourced.remove(new SourceEffect("poison_stack",h.sourceId()));
                if(poison==null) return;
                for(int n=poison.count;n>0 && m.hp>0;n--) {
                    if(m instanceof Mob mob) hit((Hero)h,mob,n,false);
                    else if(h instanceof Mob mob) monsterDamage(mob.id,(Hero)m,Math.min(m.hp,n));
                    else if(hostile((Hero)h,(Hero)m)) {
                        boolean duel=((Hero)h).active();
                        duelHit((Hero)h,(Hero)m,n,true,false);
                        if(duel && !((Hero)h).active()) break;
                    }
                    else break;
                }
            }
            case "guard_cut" -> debuff(h,m,"guard_cut",t,1,10);
            case "shatter" -> debuff(h,m,"shattered_defense",t,1,1);
            case "auto_attack_waraxe" -> { if(h.count("blood_rush")>0) debuff(h,m,"guard_cut",t,1,10); }
            case "rend" -> { int stacks=m.take("guard_cut"); if(stacks>0) debuff(h,m,"torn_guard",t,stacks,10); }
            case "life_fracture" -> {
                if(m instanceof Mob boss && (boss.prisonTicks>0 || boss.wardTicks>0 || boss.species.equals("black_dragon"))) return;
                debuff(h,m,"life_decay",t,1,10);
                m.updateMaximum();
            }
        }
    }

    // The same equipped action must use the same combo and stack rules for either actor.
    int weaponPower(Unit h,Unit m,String id,int t,boolean basic,double power) {
        double fraction=(double)m.hp/m.max;
        double gap=distance(location(h),location(m))-(h instanceof Mob ? h.radius:m.radius);
        if(m instanceof Hero target) m.impact=target.cast==null?0:target.cast.end;
        boolean winding=m.impact>0;
        long scheduled=m.impact;
        switch(id) {
            case "poisoned_cut" -> debuff(h,m,"poison_stack",t,t+1,50);
            case "flurry" -> buff(h,"flow",t,1,1);
            case "auto_attack_longsword" -> { if(h.count("measured_swing")>=2) power+=3*t; }
            case "execute" -> { if(h.take("execution_window")>0) power+=5*t; if(fraction<.4) power+=5*t; }
            case "auto_attack_scimitar" -> debuff(h,m,"bleed",t,t,50);
            case "gouge" -> debuff(h,m,"deep_wound",t,1,1);
            case "auto_attack_flail" -> {
                if(shielded(m)) power*=2;
            }
            case "shatter" -> {
                for(String key:SHIELDS) {
                    var shield=m.effects.get(key);
                    if(shield==null || shield.count<=0) continue;
                    shield.count-=shield.count*35/100;
                }
            }
            case "rattle" -> debuff(h,m,"rattled",t,1,1);
            case "bonk" -> {
                if(m.sourced.remove(new SourceEffect("rattled",h.sourceId()))!=null || m.impact>0) apply(m,"bonk_stun",t,1,1,h.sourceId(),Math.min(t,5)*100L);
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
            case "reaping_edge" -> { if(fraction<.5) power+=2; }
            case "curse" -> {
                debuff(h,m,"curse_dot",t,2+t*2,50);
                // Curse is a landed attack even though it has no direct damage.
                if(raid!=null && h instanceof Hero hero && m instanceof Mob mob) raid.recordAttacker(hero,mob);
                return 0;
            }
            case "kindle","firebolt" -> apply(m,"burn",t,(basic?1:2)+(t-1)/2,5,h.sourceId(),0);
            case "auto_attack_s_staff" -> debuff(h,m,"chilled",t,1,1);
            case "dstaff_entangling_roots" -> {
                debuff(h,m,m.take("chilled")>0?"nature_root":"chilled",t,1,1);
                buff(h,"druid_regen",t,1,1);
            }
            case "gbow_confident_shot" -> power+=(t+1)*h.count("trained_shot");
            case "auto_attack_recurve_bow" -> {
                var marks=m.disruption.computeIfAbsent(h.sourceId(),ignored->new Effect());
                if(marks.order==0) marks.order=++m.effectSequence;
                marks.source=h.sourceId();
                marks.tier=t;
                marks.count=Math.min(3,marks.count+1);
                marks.end=now+value(BOOK.getAsJsonObject("disrupt"),"duration_ms")/10;
            }
            case "rbow_silencing_arrow" -> {
                var marks=m.disruption.remove(h.sourceId());
                if(marks!=null && marks.end>now) {
                    apply(m,"silenced",t,1,1,h.sourceId(),20+50L*marks.count);
                    m.impact=0;
                }
            }
            case "aspis_shield_slam" -> {
                knockback(m,location(h));
                if(m instanceof Mob) m.impact=0;
                debuff(h,m,"aspis_stun",t,1,1);
            }
        }
        if(winding && m instanceof Mob boss && boss.species.equals("black_dragon")) m.impact=scheduled;
        if(winding && m instanceof Mob && m.impact==0) event("broken",h.sourceId(),m.id,id,0);
        if(m instanceof Hero defender && defender.cast!=null && (m.impact==0 || defender.controlled()))
            interrupt(defender);
        return Math.max(1,(int)Math.round(power));
    }

    void hit(Hero h,Mob m,int damage) {
        hit(h,m,damage,true);
    }

    // Only a new direct strike from a different living character breaks a seal.
    // Periodic damage and remaining hits of the prisoner's combo cannot rescue them.
    void hit(Hero h,Mob m,int damage,boolean direct) {
        hit(h,m,damage,direct,direct);
    }
    void hit(Hero h,Mob m,int damage,boolean direct,boolean leech) {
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
                    String boss=m.sealName();
                    for(var ally:heroes.values()) if(distance(pos(ally),m.point)<22)
                        ally.message=m.collector() ? (ally==h?"Blood contract! An ally must strike Veyl.":"Strike Veyl to void the contract!") :
                                ally==h?"Sun seal! Another player must strike "+boss+".":"Strike "+boss+" to break the sun seal!";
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
        if(raid!=null) damage=raid.damage(h,m,damage,direct);
        h.engage(m.id,true,now);
        int dealt=Math.min(m.hp,damage);
        m.hp-=dealt;
        if(direct && dealt>0 && m.hp>0 && m.target==0) population.retaliate(m.id,h.id);
        if(leech) h.heal(dealt*5*h.count("lifesteal")/100);
        event("hit",h.id,m.id,"",dealt);
        if(m.hp!=0 || !population.died(m.id,now)) return;
        event("death",h.id,m.id,m.species,0);
        for(var player:heroes.values()) if(player.target==m.id) { cancel(player); if(player==h) player.disengage(); }
        try {
            h.bag.defeat(m.species,m.point,anchor(m));
            h.loot=true;
        } catch(java.sql.SQLException | IllegalArgumentException e) {
            h.message="Could not save loot";
            e.printStackTrace();
        }
    }

    void duelHit(Hero source,Hero h,int damage,boolean piercing) {
        duelHit(source,h,damage,piercing,true);
    }
    void duelHit(Hero source,Hero h,int damage,boolean piercing,boolean leech) {
        if(now<source.duelReady || now<h.duelReady || !hostile(source,h) || h.hp<=0) return;
        source.engage(-h.id,true,now);
        h.engage(-source.id,false,now);
        int loss=leech?mitigate(h,damage,-source.id,piercing):Math.min(h.hp,damage);
        if(!leech) revengeOnDamage(h,loss);
        h.hp-=loss;
        h.rest=now+500;
        if(leech) source.heal(loss*5*source.count("lifesteal")/100);
        event("duel_hit",source.id,h.id,"",loss);
        if(h.hp==0) {
            if(h.active()) endDuel(h,true);
            else { if(source.target==-h.id) source.disengage(); down(h,0); }
        }
    }

    static int defense(Hero h) {
        int armor=(int)Math.round(h.stat("defense")*(1+.01*h.stat("defense_percent")));
        armor+=6*h.count("kite_guard")+30*h.count("tower_wall");
        armor=Math.max(0,armor-3*h.count("guard_cut")-10*h.count("torn_guard")-15*h.count("shattered_defense"));
        return armor*(100+5*h.count("iron_will"))/100;
    }

    void revengeOnDamage(Hero h,int loss) {
        var revenge=h.effects.get("revenge_stack");
        if(revenge!=null && loss>0 && loss<h.hp)
            buff(h,"revenge_stack",revenge.tier,STACKS[revenge.tier],50);
    }

    int mitigate(Hero h,int damage,int from) {
        return mitigate(h,damage,from,false);
    }

    int mitigate(Hero h,int damage,int from,boolean piercing) {
        int armor=defense(h);
        var block=h.effects.remove("timed_block");
        if(block!=null) {
            damage=damage*(38-block.tier*3)/100;
            buff(h,"counter_strike",block.tier,1,1);
            event("block",h.id,from,"round_bash",block.tier);
        }
        // Drain shields in application order, even after refreshing an older one.
        while(!piercing && damage>0) {
            String key=null;
            Effect shield=null;
            for(String name:SHIELDS) {
                var current=h.effects.get(name);
                if(current!=null && current.count>0 && (shield==null || current.order<shield.order)) {
                    shield=current;
                    key=name;
                }
            }
            if(shield==null) break;
            int absorbed=Math.min(shield.count,damage);
            damage-=absorbed;
            shield.count-=absorbed;
            shield.absorbed+=absorbed;
            event("block",h.id,from,key,shield.tier);
        }
        // Legacy DamagePipeline consumes shields before percentage mitigation.
        int loss=Math.min(h.hp,damage==0 || piercing?damage:Math.max(1,damage*100/(100+armor)));
        revengeOnDamage(h,loss);
        return loss;
    }

    void incoming(Mob m,Hero h) {
        incoming(m,h,1);
    }

    void incoming(Mob m,Hero h,int shares) {
        int power=m.nova?Math.max(1,m.novaPower/shares):m.power;
        String id="";
        int t=0;
        double fraction=(double)h.hp/h.max;
        boolean shielded=false;
        if(!m.pending.isEmpty() && !m.nova) {
            var row=BOOK.getAsJsonObject(m.pending);
            t=tier(m.pending);
            id=base(m.pending);
            boolean basic=m.pending.equals(m.basic);
            double raw=value(row,"base_power")+(m.attack+3*m.count("confident_shot"))*row.get("attack_power_multiplier").getAsDouble()
                    +(m.skillPower*Math.max(0,100-5*m.disruptStacks())/100)*row.get("skill_power_multiplier").getAsDouble();
            shielded=id.equals("shatter") && shielded(h);
            power=weaponPower(m,h,id,t,basic,raw);
            if(!basic) m.consumeDisrupt();
            if(power==0) return;
        }
        for(int i=0;i<hits(id) && h.hp>0;i++) {
            int loss=mitigate(h,power,m.id,id.equals("lunge"));
            if(m.collector() && !m.nova && m.wardOwner==0 && loss>0)
                m.hp=Math.min(m.max,m.hp+loss/2);
            if(!m.onHit.isEmpty() && loss>0 && loss<h.hp)
                apply(h,m.onHit,m.innateTier,m.stacks,7,-m.id,0);
            monsterDamage(m.id,h,loss);
        }
        if(!shielded && !id.isEmpty() && h.hp>0) afterHit(m,h,id,t,fraction);
    }

    void monsterDamage(int monsterId,Hero h,int loss) {
        h.engage(monsterId,false,now);
        h.hp-=loss;
        h.rest=now+500;
        event("hurt",monsterId,h.id,"",loss);
        if(h.hp==0) down(h,monsterId);
    }

    void down(Hero h,int monsterId) {
        h.disengage();
        h.max=h.original;
        cancel(h);
        h.clearEffects();
        endDuel(h,false);
        h.revive=now+300;
        world.stop(h.id,now);
        for(var other:heroes.values()) {
            if(other.target==-h.id) cancel(other);
            if(other.inspected==-h.id) other.inspected=0;
        }
        event("down",monsterId,h.id,"",0);
    }

    void effects(Unit u) {
        for(var it=u.sourced.entrySet().iterator();it.hasNext();) {
            var entry=it.next();
            String key=entry.getKey().key;
            var dot=entry.getValue();
            if(dot.next<=now && dot.next<=dot.end) {
                dot.next+=period(key);
                Hero caster=heroes.get(dot.source);
                Mob monster=mobs.get(-dot.source);
                int power=caster!=null?caster.attackPower():monster!=null?monster.attack:0;
                int damage=switch(key) {
                    case "burn" -> 2*dot.count;
                    case "bleed" -> (Math.max(1,u.max/100)+dot.count)*(u.count("deep_wound")>0?2:1);
                    case "poison_stack" -> dot.count--;
                    case "curse_dot" -> dot.count+power*(dot.tier+1)/20;
                    default -> 0;
                };
                if(damage>0 && caster!=null && u instanceof Mob m) hit(caster,m,damage,false);
                if(damage>0 && u instanceof Hero h) {
                    if(hostile(caster,h)) {
                        boolean duel=h.active();
                        duelHit(caster,h,damage,true,false);
                        if(h.hp<=0 || (duel && !h.active())) return;
                    } else if(monster!=null) {
                        revengeOnDamage(h,damage);
                        monsterDamage(-dot.source,h,Math.min(h.hp,damage));
                    }
                }
                if(u.hp<=0) return;
            }
            if(dot.end<=now || dot.count==0) {
                it.remove();
                if(key.equals("life_decay")) u.updateMaximum();
            }
        }
        u.disruption.values().removeIf(mark->mark.end<=now);
        for(var it=u.effects.entrySet().iterator();it.hasNext();) {
            var entry=it.next();
            String key=entry.getKey();
            var e=entry.getValue();
            if(e.next<=now && e.next<=e.end) {
                e.next+=period(key);
                int n=e.count;
                if(key.equals("touch_of_nature")) u.heal(5*n);
                if(key.equals("druid_regen")) u.heal(6);
                if(key.equals("ramp_run")) e.count=Math.min(12,n+1);
            }
            if((e.end>0 && e.end<=now) || e.count<=0) {
                if(key.equals("bulwark_shield")) u.heal(e.absorbed*30/100);
                it.remove();
            }
        }
    }

    static int slow(Unit u) {
        return 50*u.count("wall_slow")+20*u.count("impale_slow")+10*u.count("chilled")+18*u.count("trident_slow")+6*u.count("spear_slow");
    }

    void turn(Mob m) {
        if(raid!=null && raid.handles(m)) { raid.turn(m); return; }
        if(m.wardOwner!=0) {
            var owner=heroes.get(m.wardOwner);
            if(now>=m.wardEnd || owner==null || owner.hp<=0 || distance(pos(owner),m.point)>16) {
                m.wardOwner=m.seals=0;
                m.hp=m.original;
                m.clearEffects();
                if(owner!=null) owner.message=m.collector()?"Veyl collected the debt.":"The eclipse restored "+m.sealName()+".";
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
                m.clearEffects();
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
                !(m.count("silenced")>0 && m.basic.isEmpty() && m.reach>2)) {
            m.victim=victim.id;
            boolean enraged=m.hp*2<=m.original;
            int delay=enraged && m.enragedDelay>0?m.enragedDelay:m.delay;
            int interval=enraged && m.enragedInterval>0?m.enragedInterval:m.interval;
            int speed=m.speed+30*m.count("flow")+5*m.count("trained_shot");
            m.nova=m.novaRadius>0 && ++m.casts%2==0;
            if(m.nova) delay=m.novaDelay>0 ? m.novaDelay : delay+45;
            m.pending=m.basic;
            if(m.count("silenced")==0) for(String action:m.skills) {
                var row=BOOK.getAsJsonObject(action);
                if(now<m.cooldowns.getOrDefault(action,0L)) continue;
                if(!inRange(victim,m,Math.min(m.reach,value(row,"trigger_range")))) continue;
                m.pending=action;
                m.cooldowns.put(action,now+(long)value(row,"cooldown_ms")*Math.max(10,100+15*m.count("rattled")-m.reduction)/1000);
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
        if(h.opponent!=0 && (h.active()?distance(h.duelStart,pos(h))>30:now>=h.expires)) {
            var other=heroes.get(h.opponent);
            boolean expired=!h.active();
            endDuel(h,false);
            if(expired && other!=null) h.message=other.message="Duel invitation expired";
        }
        if(now<h.duelReady) return;
        effects(h);
        if(h.hp<=0) return;
        // After the initial turn, follow the current edge around corners.
        if(world.snapshot(h.id).owner()==MovementOwner.MANUAL && now-h.headingTick>10) {
            var edge=world.location(h.id);
            if(!edge.end().equals(edge.start())) {
                h.dx=edge.end().x()-edge.start().x();
                h.dz=edge.end().y()-edge.start().y();
            }
        }
        if(h.work!=null) gathering.advance(this,h);
        if(h.rooted()) world.stop(h.id,now);
        if(h.controlled()) {
            interrupt(h);
            return;
        }
        if(world.snapshot(h.id).owner()==MovementOwner.FORCED) return;
        if(now>=h.nextStride && h.ring("starling_ring") && world.snapshot(h.id).moving()) {
            event("ring",h.id,0,"run",0);
            h.nextStride=now+72;
        }
        world.speed(h.id,100+h.stat("move_speed_percent")+50*h.count("run_away")+5*h.count("ramp_run")
                +h.necklaceSpeed("verdant")-20*h.count("lunge_recovery")-slow(h));
        if(h.cast!=null) {
            if(!h.committed && now>=h.executionAt) {
                commit(h,h.cast,h.executionAt);
                h.committed=true;
            }
            if(now>=h.cast.end) {
                finish(h);
            }
            return;
        }
        if(h.inspected!=0 && inspectable(h,h.inspected)==null) h.inspected=0;
        if(h.target==0) {
            if(now>=h.rest) {
                if(h.hp<h.max && h.ring("mossbound_ring")) event("ring",h.id,0,"rest",0);
                h.heal(9+h.stat("base_regen"));
                h.rest=now+100;
            }
            return;
        }
        var m=victim(h,h.target);
        if(m==null || m.hp==0 || m.count("stealth")>0 || distance(pos(h),location(m))>30) { cancel(h); return; }
        if(world.snapshot(h.id).owner()==MovementOwner.MANUAL) return;
        if(h.pendingSkill!=0) {
            int slot=h.pendingSkill;
            var row=BOOK.getAsJsonObject(h.action(slot));
            if(row==null || h.rooted() || h.count("silenced")>0) {
                h.pendingSkill=0;
                world.stop(h.id,now);
            } else if(inRange(h,m,value(row,"trigger_range"))) {
                h.pendingSkill=0;
                use(h,slot);
            } else if(now>=h.route) {
                h.route=now+40;
                if(!world.chase(h.id,anchor(m),now)) cancel(h);
            }
            return;
        }
        if(inRange(h,m,value(BOOK.getAsJsonObject(h.action(0)),"trigger_range"))) {
            if(world.snapshot(h.id).moving()) world.stop(h.id,now);
            use(h,0);
        } else if(!h.manual && !h.rooted() && now>=h.route) {
            h.route=now+40;
            if(!world.chase(h.id,anchor(m),now)) { cancel(h); h.message="No clear approach"; }
        }
    }

    private boolean settled;
    void settleArena(long tick) {
        settled=true;
        now=tick;
        for(var h:heroes.values()) {
            cancel(h);
            world.stop(h.id,tick);
        }
    }

    void step(long tick) {
        now=tick;
        if(settled) return;
        gathering.respawn(now);
        var live=new HashSet<Integer>();
        if(population!=null) for(var v:population.snapshot()) {
            var m=mobs.computeIfAbsent(v.id(),k->new Mob(v));
            if(m.point==null) population.body(m.id,m.reach,m.radius);
            m.point=v.position();
            m.target=v.target();
            live.add(v.id());
        }
        mobs.keySet().retainAll(live);
        if(raid!=null) raid.refresh(live);
        for(var h:heroes.values()) turn(h);
        for(var m:mobs.values()) if(m.hp>0) turn(m);
    }

    record Windup(String key,int victim,long start,long end,double reach,Double yaw) {}
    record Status(int hp,int max,int target,String name,Map<String,Effect> effects,Cast cast,Windup windup,Boolean hostile) {}
    record Frame(long tick,List<Gathering.State> resources,Map<Integer,Status> heroes,Map<Integer,Status> monsters,List<Object> events,
                 Map<String,Long> cooldowns,long gcd,String message,int opponent,boolean invited,boolean duel,long duelReady,String opponentName,boolean pvp,int inspected,int engagement,Set<Integer> foes) {}
    Map<String,Effect> visible(Unit u,Hero viewer) {
        if(u.sourced.isEmpty() && u.disruption.isEmpty() && !(u instanceof Mob m && m.wardOwner!=0)) return u.effects;
        var result=new TreeMap<>(u.effects);
        u.sourced.forEach((key,dot)->{
            var total=result.computeIfAbsent(key.key,k->new Effect());
            total.count+=dot.count;
            total.end=Math.max(total.end,dot.end);
            total.tier=Math.max(total.tier,dot.tier);
        });
        // Preserve the archer and tier on both sides of a duel. Only combine
        // marks when the victim actually has more than one source.
        if((u==viewer || region.equals("arena")) && u.disruption.size()==1) {
            result.put("disrupt",u.disruption.values().iterator().next());
        } else if(u==viewer && !u.disruption.isEmpty()) {
            var marks=new Effect();
            marks.count=u.disruptStacks();
            for(var mark:u.disruption.values()) {
                marks.end=Math.max(marks.end,mark.end);
                marks.tier=Math.max(marks.tier,mark.tier);
            }
            result.put("disrupt",marks);
        } else if(u.disruption.containsKey(viewer.id)) result.put("disrupt",u.disruption.get(viewer.id));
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
        for(var h:heroes.values()) people.put(h.id,new Status(h.hp,h.max,h.target,h.name,visible(h,viewer),h.cast,null,hostile(viewer,h)));
        for(var m:mobs.values()) if(raid!=null && raid.handles(m) || m.impact>now || !m.basic.isEmpty() || m.hp!=m.original || !m.effects.isEmpty() || !m.sourced.isEmpty() || m.disruption.containsKey(viewer.id))
            enemies.put(m.id,new Status(m.hp,m.max,m.target,null,visible(m,viewer),null,
                    raid!=null && raid.handles(m) ? raid.casts.get(m.id) : m.hp>0 && m.impact>now ? new Windup(m.castKey(),
                            m.victim,m.windupStart,m.impact,(m.nova?m.novaRadius:m.reach)+m.radius,null) : null,null));
        var timers=new TreeMap<String,Long>();
        for(int i=1;i<SLOTS.length;i++) {
            var item=viewer.worn.get(SLOTS[i]);
            if(item==null) continue;
            long end=viewer.cooldown.getOrDefault(item.uid(),0L);
            if(end>now && !viewer.action(i).isEmpty()) timers.put(viewer.action(i),end);
        }
        // The camera owner needs an inert self entry for HUD interpolation, never a combat target.
        if(region.equals("arena") && !people.containsKey(viewer.id))
            people.put(viewer.id,new Status(viewer.hp,viewer.max,0,viewer.name,Map.of(),null,null,false));
        viewer.foes.values().removeIf(until->until<=now);
        var result=new Frame(now,gathering.snapshot(),people,enemies,events,timers,viewer.gcd,viewer.message,viewer.opponent,viewer.invited,viewer.active(),viewer.duelReady,heroes.containsKey(viewer.opponent)?heroes.get(viewer.opponent).name:"",openPvp(),viewer.inspected,viewer.combat(now),Set.copyOf(viewer.foes.keySet()));
        viewer.message="";
        return result;
    }
}
