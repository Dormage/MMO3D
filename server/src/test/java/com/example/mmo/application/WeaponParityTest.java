package com.example.mmo.application;

import com.example.mmo.game.MonsterPopulation;
import com.example.mmo.game.navigation.NavigationMap.Point;
import static com.example.mmo.application.BattleTest.check;

/** Test damage and effect outcomes separately from BattleTest's action lifecycle checks. */
final class WeaponParityTest {
    private final Battle battle;
    private final Battle.Hero hero;
    private final Battle.Mob target;
    private final int tier;

    private WeaponParityTest(Battle battle,Battle.Hero player,int tier) {
        this.battle=battle;
        this.tier=tier;
        hero=new Battle.Hero(player.id,player.bag);
        hero.stats.clear();
        hero.hp=hero.max=hero.original=10000;
        target=new Battle.Mob(new MonsterPopulation.View(99999,"golem1",battle.pos(hero),0));
        target.point=battle.pos(hero);
        target.defense=0;
        target.hp=target.max=target.original=100000;
    }

    private int strike(String action) {
        String key=action+"_t"+tier;
        var row=Battle.BOOK.getAsJsonObject(key);
        int before=target.hp;
        battle.strike(hero,target,new Battle.Cast(row.has("cooldown_ms")?1:0,key,target.id,0,0),row);
        return before-target.hp;
    }

    private int base(String action) {
        return Battle.value(Battle.BOOK.getAsJsonObject(action+"_t"+tier),"base_power");
    }

    private void combos() {
        target.defense=20;
        check(strike("guard_cut")==base("guard_cut")*100/120,"Guard Cut applied too early");
        strike("guard_cut");
        check(strike("rend")==base("rend")*100/114 && target.count("guard_cut")==0 &&
                target.count("torn_guard")==2,"Guard Cut conversion");
        target.clearEffects();
        target.defense=0;
        strike("waraxe_blood_rush");
        strike("auto_attack_waraxe");
        check(target.count("guard_cut")==1,"Blood Rush");
        target.clearEffects();
        hero.clearEffects();
        strike("auto_attack_longsword");
        strike("auto_attack_longsword");
        check(strike("auto_attack_longsword")==base("auto_attack_longsword")+3*tier,"Third swing");
        target.hp=30000;
        check(strike("execute")==base("execute")+10*tier && hero.count("execution_window")==0,"Execute");
        hero.hp=9000;
        check(strike("reaping_edge")==base("reaping_edge")+2 && hero.hp==9010,"Reaping Edge");
        strike("harvest");
        check(hero.hp==9060,"Empowered Harvest");
        target.hp=target.max;
        strike("harvest");
        check(hero.hp==9090,"Harvest");
        strike("rattle");
        strike("bonk");
        check(target.count("rattled")==0 && target.effects.get("bonk_stun").end==battle.now+100*Math.min(5,tier),"Bonk");
        target.clearEffects();
        hero.clearEffects();
        var pos=battle.pos(hero);
        target.radius=.5;
        target.point=new Point(pos.x()+2500,pos.y(),pos.height());
        check(strike("auto_attack_trident")==base("auto_attack_trident")*6 && Battle.slow(target)==18,"Trident");
        check(strike("impale")==base("impale")*6 && Battle.slow(target)==38,"Impale");
        target.clearEffects();
        check(strike("auto_attack_long_spear")==base("auto_attack_long_spear")*2 && Battle.slow(target)==6,"Spear");
        target.defense=100;
        check(strike("lunge")==base("lunge")*2,"Lunge bypass");
        target.defense=0;
        target.clearEffects();
    }

    private void dots() {
        strike("poisoned_cut");
        strike("poisoned_cut");
        int n=(tier+1)*2;
        battle.apply(target,"poison_stack",1,2,50,hero.id+1,0);
        check(strike("flurry")==base("flurry")+n*(n+1)/2 && target.count("poison_stack")==2 &&
                hero.count("flow")==1,"Flurry must unroll only its own poison");
        target.clearEffects();
        for(int i=0;i<26;i++) strike("poisoned_cut");
        check(target.count("poison_stack")==50,"Poison cap");
        for(int i=0;i<6;i++) { battle.now+=100; battle.effects(target); }
        check(target.count("poison_stack")==44,"Poison must last until depleted");
        target.clearEffects();
        strike("auto_attack_scimitar");
        strike("auto_attack_scimitar");
        strike("gouge");
        int hp=target.hp;
        battle.now+=100;
        battle.effects(target);
        check(hp-target.hp==2*(target.max/100+2*tier),"Deep Wound and bleed");
        target.clearEffects();
        strike("kindle");
        battle.now+=50;
        strike("firebolt");
        int stacks=Math.min(5,3+2*((tier-1)/2));
        hp=target.hp;
        battle.now+=50;
        battle.effects(target);
        check(target.count("burn")==stacks && hp-target.hp==2*stacks,"Burn refresh");
        target.clearEffects();
        strike("life_fracture");
        check(target.max==92000 && target.hp<=target.max,"Life Decay");
        target.clearEffects();
        target.max=target.original;
    }

    private void ranged() {
        strike("auto_attack_s_staff");
        strike("dstaff_entangling_roots");
        check(target.count("chilled")==0 && target.count("nature_root")==1 && hero.count("druid_regen")==1,"Roots");
        for(int i=0;i<6;i++) strike("auto_attack_great_bow");
        check(strike("gbow_confident_shot")==base("gbow_confident_shot")+5*(tier+1),"Bow damage");
        check(hero.count("trained_shot")==0 && hero.count("confident_shot")==5,"Bow conversion");
        check(strike("auto_attack_great_bow")==base("auto_attack_great_bow")+15,"Bow followup");
        strike("rbow_silencing_arrow");
        check(target.count("silenced")==0,"Unmarked silence");
        for(int n=1;n<=3;n++) {
            for(int i=0;i<n;i++) strike("auto_attack_recurve_bow");
            strike("rbow_silencing_arrow");
            check(target.disruption.isEmpty() && target.effects.get("silenced").end==battle.now+20+50*n,"Silence duration");
        }
        hero.clearEffects();
        target.clearEffects();
    }

    private void shields() {
        battle.self(hero,"tower_wall",tier);
        check(hero.count("tower_bubble")==100 && Battle.slow(hero)==50 && hero.count("displacement_immune")==1,"Tower");
        check(battle.weaponPower(target,hero,"auto_attack_flail",tier,true,10)==20,"Flail vs shield");
        battle.weaponPower(target,hero,"shatter",tier,false,10);
        check(hero.count("tower_bubble")==65 && hero.count("shattered_defense")==0,"Shatter vs shield");
        strike("shatter");
        check(target.count("shattered_defense")==1,"Unshielded Shatter");
        hero.clearEffects();
        battle.self(hero,"kite_guarded_advance",tier);
        check(Battle.defense(hero)==6*tier,"Kite");
        hero.clearEffects();
        battle.self(hero,"round_bash",tier);
        check(battle.mitigate(hero,100,1)==38-3*tier && hero.count("counter_strike")==1,"Round shield");
        strike("aspis_shield_slam");
        check(target.count("aspis_stun")==1 && hero.count("counter_strike")==0,"Aspis and counter");
    }

    private void armor() {
        hero.clearEffects();
        int stacks=new int[]{0,2,3,4,5,6,8}[tier];
        hero.stats.put("defense",37);
        battle.self(hero,"plate_chestplate_guardian",tier);
        int shield=20+5*tier+37*(12+3*tier)/10;
        check(hero.count("guardian_shield")==shield,"Guardian defense scaling");
        battle.self(hero,"plate_chestplate_guardian",tier);
        check(hero.count("guardian_shield")==2*shield,"Guardian reapplication");
        battle.debuff(target,hero,"nature_root",tier,1,1);
        check(!hero.rooted(),"Guardian CC guard");
        hero.clearEffects();
        battle.self(hero,"mail_hauberk_revenge",tier);
        battle.mitigate(hero,10,1);
        check(hero.count("revenge_stack")==2*stacks,"Revenge per hit");
        battle.self(hero,"lhelmet_hunters_speed",tier);
        check(hero.speed()==100+5*stacks,"Hunter speed");
        battle.self(hero,"pants_haste",tier);
        check(hero.cooldown(1000)==100-5*stacks,"Haste cooldown");
        battle.debuff(target,hero,"life_decay",tier,1,10);
        hero.updateMaximum();
        battle.buff(hero,"wall_slow",tier,1,1);
        battle.buff(hero,"lunge_recovery",tier,1,1);
        battle.debuff(target,hero,"nature_root",tier,1,1);
        battle.self(hero,"coif_cleanse",tier);
        check(hero.max==hero.original && hero.count("wall_slow")==0 && hero.rooted()
                && hero.count("lunge_recovery")==1 && hero.count("revenge_stack")==2*stacks,"Soft cleanse");
        hero.clearEffects();
        hero.hp=100;
        battle.self(hero,"life_charge",tier);
        battle.hit(hero,target,19);
        check(hero.hp==100+19*5*stacks/100,"Life Charge rounds down");
        battle.self(hero,"pleggings_brace",tier);
        battle.mitigate(hero,19,1);
        hero.hp=100;
        hero.effects.get("bulwark_shield").count=0;
        battle.effects(hero);
        check(hero.hp==105,"Bulwark heal rounds down");
        battle.self(hero,"leggings_kick",tier);
        check(hero.hp==125+10*tier && hero.count("patch_up_shield")==20+10*tier,"Patch Up");
    }

    private void necklace(String name) {
        hero.worn=java.util.Map.of("neck",new InventoryService.Bag().mint(name+"_amulet",tier,1));
    }

    private void accessories() {
        hero.clearEffects();
        target.clearEffects();
        hero.stats.clear();
        hero.hp=100;
        hero.stats.put("skill_power",19);
        necklace("sunward");
        battle.self(hero,"chood_focus",1);
        battle.weaponPassive(hero);
        check(hero.hp==100+20*(10+5*tier)/100,"Sunward uses focused skill power");
        for(String family:java.util.List.of("verdant","veilstitch")) {
            necklace(family);
            battle.weaponPassive(hero);
            battle.weaponPassive(hero);
            var effect=hero.effects.get(family+"_skill_speed_t"+tier);
            check(effect.count==tier+2 && effect.end==battle.now+200 && effect.tier==tier
                    && hero.necklaceSpeed(family)==10+5*tier,"Speed refresh and cap");
        }
        necklace("nullstone");
        battle.debuff(target,hero,"nature_root",tier,1,1);
        battle.buff(hero,"wall_slow",tier,1,1);
        battle.debuff(target,hero,"life_decay",tier,1,10);
        hero.updateMaximum();
        battle.debuff(target,hero,"guard_cut",tier,3,10);
        battle.weaponPassive(hero);
        check(hero.count("wall_slow")==0 && hero.max<hero.original,"Purge respects application order");
        battle.weaponPassive(hero);
        check(hero.rooted() && hero.max==hero.original && hero.count("guard_cut")==3,"Purge one soft effect");
        hero.clearEffects();
        hero.stats.clear();
        target.defense=100;
        necklace("stormglass");
        int raw=base("guard_cut");
        check(strike("guard_cut")==raw/2+(raw*(10+5*tier)+99)/100,"Stormglass bypasses defense");
        target.clearEffects();
        target.defense=0;
        target.point=battle.pos(hero);
        int perHit=Math.max(1,base("auto_attack_trident")/2);
        check(strike("auto_attack_trident")==3*perHit+(perHit*(10+5*tier)+99)/100,"One bonus per triple jab");
        check(strike("curse")==0,"No bonus on debuff-only attack");
    }

    private void combined() {
        hero.clearEffects();
        target.clearEffects();
        hero.worn=java.util.Map.of();
        hero.stats.clear();
        target.defense=0;
        target.point=battle.pos(hero);
        hero.hp=1000;
        battle.self(hero,"mail_hauberk_revenge",tier);
        int stacks=hero.count("revenge_stack");
        battle.self(hero,"pleggings_brace",tier);
        int first=hero.count("bulwark_shield");
        battle.self(hero,"tower_wall",tier);
        int second=hero.count("tower_bubble");
        check(battle.mitigate(hero,first+7,1)==0 && hero.count("tower_bubble")==second-7
                && hero.count("bulwark_shield")==0 && hero.count("revenge_stack")==stacks,
                "Absorb oldest shield first, no Revenge through full absorption");
        check(battle.mitigate(hero,second+6,1)==10 && hero.count("revenge_stack")==2*stacks,
                "Defense after absorption, one surviving hit for Revenge");
        hero.clearEffects();
        battle.self(hero,"round_bash",tier);
        battle.mitigate(hero,100,1);
        battle.buff(hero,"blink_focus",tier,1,1);
        int percent=300+20*tier;
        check(strike("rend")==base("rend")*percent/100,"Counter and Blink add");
        check(strike("rend")==base("rend"),"Conditional bonuses consumed once");
        necklace("stormglass");
        battle.buff(hero,"counter_strike",tier,1,1);
        int raw=base("guard_cut");
        check(strike("guard_cut")==raw*(percent-20)/100+(raw*(10+5*tier)+99)/100,
                "Stormglass uses unboosted base");
        battle.self(hero,"life_charge",tier);
        int hp=hero.hp;
        battle.hit(hero,target,100,false);
        check(hero.hp==hp,"Periodic damage must not leech");
    }

    private void twoHanded() {
        hero.clearEffects();
        target.clearEffects();
        hero.stats.clear();
        hero.worn=java.util.Map.of();
        hero.stats.put("skill_power",40);
        hero.stats.put("attack_power",20);
        hero.stats.put("combat_speed_percent",13);
        hero.stats.put("cooldown_reduction_percent",10);
        int stacks=new int[]{0,2,3,4,5,6,8}[tier];
        battle.self(hero,"chood_focus",tier);
        battle.self(hero,"pants_haste",tier);
        int skillPower=40+2*stacks;
        check(hero.cooldown(7000)==7*(90-5*stacks),"Haste plus ring cooldown");
        for(int i=0;i<3;i++) strike("auto_attack_great_bow");
        necklace("veilstitch");
        battle.weaponPassive(hero);
        int speed=113+15+5*(tier+2);
        check(hero.adjusted(800)==8000/speed,"Trained Shot, Veilstitch and speed ring");
        check(strike("gbow_confident_shot")==base("gbow_confident_shot")+skillPower+3*(tier+1),
                "Confident Shot with Focus");
        check(hero.speed()==speed-15 && hero.attackPower()==29*(100+5*stacks)/100,
                "Trained Shot converts speed to focused attack power");

        target.clearEffects();
        battle.self(hero,"life_charge",tier);
        hero.hp=100;
        int damage=base("firebolt")+skillPower;
        check(strike("firebolt")==damage && hero.hp==100+damage*5*stacks/100,"Firebolt lifesteal");
        int before=hero.hp;
        battle.now+=100;
        battle.effects(target);
        check(hero.hp==before,"Burn must not trigger Life Charge");

        target.clearEffects();
        target.point=battle.pos(hero);
        battle.buff(hero,"blink_focus",tier,1,1);
        int perHit=(base("impale")+skillPower)/2;
        check(strike("impale")==perHit*120/100+2*perHit,"Blink boosts only first Impale hit");
        target.clearEffects();
        check(strike("curse")==0,"Focused Curse applies stacks without a hit");
        int hp=target.hp;
        battle.now+=300;
        battle.effects(target);
        check(hp-target.hp==2+tier*2+hero.attackPower()*(tier+1)/20,"Curse uses boosted attack power");
    }

    static void run(Battle battle,Battle.Hero player) {
        for(int tier=1;tier<=6;tier++) {
            var test=new WeaponParityTest(battle,player,tier);
            test.combos();
            test.dots();
            test.ranged();
            test.shields();
            test.armor();
            test.accessories();
            test.combined();
            // Periodic effects resolve their caster through the live hero registry.
            var previous=battle.heroes.put(player.id,test.hero);
            try {
                test.twoHanded();
            } finally {
                if(previous==null) battle.heroes.remove(player.id);
                else battle.heroes.put(player.id,previous);
            }
        }
        battle.events.clear();
        System.out.println("Weapon combos, DoTs, ranged effects, shields, armor and accessories passed at all six tiers");
    }
}
