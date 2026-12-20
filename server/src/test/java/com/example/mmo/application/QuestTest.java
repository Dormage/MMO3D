package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.server.event.*;
import com.example.mmo.server.event.game.*;
import com.google.gson.*;
import java.nio.file.*;
import java.util.*;

public final class QuestTest {
    private static final String FILE = """
            {
              "schema":1,"revision":1,"quests":{
                "collect_quest":{"title":"Collect","summary":"Bring two guards.","active":true,
                  "giver":{"region":"town","npc":106},"turnin":{"region":"town","npc":106},"requires":[],"ordered":false,
                  "objectives":[{"id":"guards","type":"collect","label":"Bring 2 guards","item":"straight_guard","count":2,"consume":true}],
                  "rewards":{"gold":0,"items":[]},"dialogue":{"offer":{"text":"Bring guards."},"progress":{"text":"More guards."},"turnin":{"text":"Good."},"done":{"text":"Done."}}},
                "kill_quest":{"title":"Kill","summary":"Kill two wolves.","active":true,
                  "giver":{"region":"town","npc":106},"turnin":{"region":"town","npc":106},"requires":[],"ordered":false,
                  "objectives":[{"id":"wolves","type":"kill","label":"Kill 2 forest wolves","monster":"forest_wolf","count":2}],
                  "rewards":{"gold":0,"items":[]},"dialogue":{"offer":{"text":"Kill wolves."},"progress":{"text":"More wolves."},"turnin":{"text":"Good."},"done":{"text":"Done."}}},
                "gather_craft_combo":{"title":"Combo","summary":"Gather and craft.","active":true,
                  "giver":{"region":"town","npc":106},"turnin":{"region":"town","npc":106},"requires":[],"ordered":true,
                  "objectives":[
                    {"id":"wood","type":"gather","label":"Gather wood","resource":"wood","count":1},
                    {"id":"ore","type":"gather","label":"Gather ore","resource":"ore","count":1},
                    {"id":"spine","type":"craft","label":"Refine a spine","item":"longblade_spine","count":1}],
                  "rewards":{"gold":0,"items":[]},"dialogue":{"offer":{"text":"Gather and craft."},"progress":{"text":"Keep working."},"turnin":{"text":"Good."},"done":{"text":"Done."}}},
                "talk_chain":{"title":"Talk chain","summary":"Ask the banker, then report back.","active":true,
                  "giver":{"region":"town","npc":106},"turnin":{"region":"town","npc":106},"requires":[],"ordered":true,
                  "objectives":[
                    {"id":"ask","type":"talk","label":"Ask the banker","to":{"region":"town","npc":103},"dialogue":{"text":"The banker knows something."}},
                    {"id":"report","type":"deliver","label":"Report to the Hunter","to":{"region":"town","npc":106}}],
                  "rewards":{"gold":0,"items":[]},"dialogue":{"offer":{"text":"Ask around."},"progress":{"text":"Back again?"},"turnin":{"text":"Good."},"done":{"text":"Done."}}},
                "follow_up":{"title":"Follow up","summary":"Finish the chain first.","active":true,
                  "giver":{"region":"town","npc":106},"turnin":{"region":"town","npc":106},"requires":[],"ordered":false,
                  "objectives":[{"id":"chain","type":"quest","label":"Finish the talk chain","quest":"talk_chain"}],
                  "rewards":{"gold":0,"items":[]},"dialogue":{"offer":{"text":"One more thing."},"progress":{"text":"Not yet."},"turnin":{"text":"Good."},"done":{"text":"Done."}}},
                "item_delivery":{"title":"Item delivery","summary":"Take a guard to the Smith.","active":true,
                  "giver":{"region":"town","npc":106},"turnin":{"region":"town","npc":107},"requires":["talk_chain"],"ordered":false,
                  "objectives":[{"id":"goods","type":"deliver","label":"Deliver a straight guard","to":{"region":"town","npc":107},"item":"straight_guard","count":1,"dialogue":{"text":"One guard, as promised."}}],
                  "rewards":{"gold":0,"items":[]},"dialogue":{"offer":{"text":"Take this to the Smith."},"progress":{"text":"The Smith is waiting."},"turnin":{"text":"Good."},"done":{"text":"Done."}}},
                "reward_full":{"title":"Reward full","summary":"Test a failed reward.","active":true,
                  "giver":{"region":"town","npc":106},"turnin":{"region":"town","npc":106},"requires":[],"ordered":false,
                  "objectives":[{"id":"chat","type":"talk","label":"Talk to the banker","to":{"region":"town","npc":103}}],
                  "rewards":{"gold":0,"items":[{"key":"arming_sword","tier":1,"count":1}]},
                  "dialogue":{"offer":{"text":"Have a word."},"progress":{"text":"Another word."},"turnin":{"text":"Have a sword."},"done":{"text":"Done."}}}
              }
            }""";

    private final Path directory;
    private final PlayerStore store;
    private final World world;
    private final NavigationMap map;
    private final int id;
    private final ServerEventQueue queue = new ServerEventQueue();
    private final ServerEventContext context;
    private final ServerEventProcessor processor;
    private final QuestCatalog catalog;
    private final QuestCatalog.Refs refs;
    private InventoryService bag;

    private QuestTest() throws Exception {
        directory = Files.createTempDirectory(Path.of("build"), "quests-");
        store = new PlayerStore(directory.resolve("db.sqlite"));
        long account = store.authenticate("QuestTester","sample",true);
        id = store.list(account).getFirst().id();
        map = NavigationMap.load(Path.of("maps/town.nav"));
        world = new World(Map.of("town",map));
        world.spawn(id,"town");
        var questFile = directory.resolve("quests.json");
        Files.writeString(questFile, FILE);
        catalog = QuestCatalog.load(questFile);
        refs = new QuestCatalog.Refs(Set.of("town:103","town:106","town:107"),
                Set.of("straight_guard","longblade_spine","razor_fang","arming_sword"),
                Set.of("forest_wolf"));
        catalog.validateReferences(refs);
        context = new ServerEventContext(world);
        processor = new ServerEventProcessor(queue, context);
        bag = new InventoryService(id,world,store,catalog,queue::enqueue);
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private void drain() {
        long now = System.currentTimeMillis();
        context.beginTick(0,now);
        processor.drainDueEvents(now);
    }

    private void run(ServerEvent event) {
        queue.enqueue(event);
        drain();
    }

    private void accept(String quest) { run(new QuestAcceptRequestedEvent(bag.quests(),quest,106)); }
    private void complete(String quest, int npc) { run(new QuestTurnInRequestedEvent(bag.quests(),quest,npc)); }
    private void talk(int npc) { run(new NpcTalkRequestedEvent(bag.quests(),npc)); }

    private JsonObject view() {
        return JsonParser.parseString(bag.quests().view()).getAsJsonObject();
    }

    private JsonObject state(String quest) {
        return view().getAsJsonObject("states").getAsJsonObject(quest);
    }

    private boolean active(String quest) { return state(quest).get("state").getAsString().equals("active"); }
    private boolean completed(String quest) { return state(quest).get("state").getAsString().equals("completed"); }
    private boolean ready(String quest) { return state(quest).get("ready").getAsBoolean(); }

    private int count(String item) {
        int total = 0;
        var slots = JsonParser.parseString(bag.snapshot("")).getAsJsonObject().getAsJsonObject("state").getAsJsonObject("slots");
        for (var entry : slots.entrySet()) {
            if (!entry.getKey().matches("\\d+")) continue;
            var row = entry.getValue().getAsJsonObject();
            if (row.get("key").getAsString().equals(item)) total += row.get("count").getAsInt();
        }
        return total;
    }

    private JsonObject inventoryState() {
        return JsonParser.parseString(bag.snapshot("")).getAsJsonObject().getAsJsonObject("state");
    }

    private void at(int service) {
        var point = map.point(map.nearest(map.services().get(service),2300,400));
        world.despawn(id);
        world.restore(id,"town",new MovementState.Location(point,point,0));
    }

    private void run() throws Exception {
        // Collect, and repeatable availability after completion.
        accept("collect_quest");
        check(active("collect_quest"), "Collect quest was not accepted");
        check(ready("collect_quest"), "Collect quest should be ready from the starter stack");
        int before = count("straight_guard");
        complete("collect_quest",106);
        check(completed("collect_quest"), "Collect quest did not complete");
        check(count("straight_guard") == before - 2, "Collect turn-in did not consume exactly two guards");

        // Kill progress comes from authoritative defeats and then reaches turn-in readiness.
        accept("kill_quest");
        var point = world.snapshot(id).position();
        bag.defeat("forest_wolf",point,point); drain();
        check(state("kill_quest").getAsJsonObject("objectives").getAsJsonObject("wolves").get("progress").getAsInt() == 1,
                "Kill progress did not advance");
        bag.defeat("forest_wolf",point,point); drain();
        check(ready("kill_quest"), "Kill quest did not become ready");
        complete("kill_quest",106);
        check(completed("kill_quest"), "Kill quest did not complete");

        // Gather and craft in an ordered combination. Refining a spine is a craft objective.
        accept("gather_craft_combo");
        bag.gather("wood_log",1,point); drain();
        check(state("gather_craft_combo").getAsJsonObject("objectives").getAsJsonObject("wood").get("complete").getAsBoolean(),
                "Gather wood did not advance");
        bag.gather("ore",1,point); drain();
        check(state("gather_craft_combo").getAsJsonObject("objectives").getAsJsonObject("ore").get("complete").getAsBoolean(),
                "Gather ore did not advance");
        at(102);
        long revision = JsonParser.parseString(bag.snapshot("")).getAsJsonObject().getAsJsonObject("state").get("rev").getAsLong();
        String error = bag.request("{\"action\":\"refine\",\"rev\":" + revision
                + ",\"src\":\"\",\"dest\":\"\",\"key\":\"\",\"station\":102,\"offer\":\"spine\"}");
        check(error.isEmpty(), "Refine request failed: " + error);
        drain();
        check(ready("gather_craft_combo"), "Gather/craft combo did not become ready");
        complete("gather_craft_combo",106);
        check(completed("gather_craft_combo"), "Gather/craft combo did not complete");

        // Talk then deliver information, with an order gate, and a quest objective that chains.
        accept("talk_chain");
        accept("follow_up");
        check(active("follow_up"), "Follow-up quest was not accepted");
        talk(106);
        check(!ready("talk_chain"), "Talking to the wrong NPC advanced an ordered talk objective");
        talk(103);
        check(!ready("talk_chain"), "Talk objective should still need the report");
        talk(106);
        check(ready("talk_chain"), "Talk/deliver chain did not become ready");
        // A locked delivery cannot be accepted early.
        accept("item_delivery");
        var lockedView = view();
        check(!lockedView.getAsJsonObject("states").has("item_delivery"), "Locked delivery was accepted before its prerequisite");
        check(lockedView.get("message").getAsString().contains("unlocked"), "Locked delivery did not explain the prerequisite");
        complete("talk_chain",106);
        check(completed("talk_chain"), "Talk chain did not complete");
        check(ready("follow_up"), "Completion did not advance the dependent quest objective");
        complete("follow_up",106);
        check(completed("follow_up"), "Follow-up quest did not complete");

        // It can be accepted after the prerequisite and delivers an actual item.
        accept("item_delivery");
        check(active("item_delivery"), "Unlocked delivery was not accepted");
        int guards = count("straight_guard");
        at(107);
        talk(107);
        check(ready("item_delivery"), "Item delivery did not become ready");
        complete("item_delivery",107);
        check(completed("item_delivery"), "Item delivery did not complete");
        check(count("straight_guard") == guards - 1, "Item delivery did not consume one guard");

        // A full bag must fail the entire turn-in, leaving quest state and inventory untouched.
        accept("reward_full");
        talk(103);
        for (int i=0; i<50; i++) if (!bag.adminGiveItem("arming_sword",1,1).isEmpty()) break;
        var beforeFailure = inventoryState();
        complete("reward_full",106);
        var failedView = view();
        check(failedView.getAsJsonObject("states").getAsJsonObject("reward_full").get("state").getAsString().equals("active"),
                "Full-bag reward silently completed the quest");
        check(inventoryState().equals(beforeFailure), "Failed reward rollback changed the inventory");
        check(failedView.get("message").getAsString().contains("room"), "Full-bag reward did not report the missing space");

        // Admin saves are one quest at a time, with structural locking while players are active.
        try {
            catalog.saveQuest("reward_full", alternate("reward_full",2), catalog.revision(), refs,
                    store.activeQuestPlayers("reward_full"));
            throw new AssertionError("Structural edit while active was accepted");
        } catch (IllegalArgumentException expected) {
            check(expected.getMessage().contains("active"), "Wrong structural lock message");
        }
        var renamed = catalog.rawQuests().getAsJsonObject("reward_full").deepCopy();
        renamed.addProperty("title","Renamed reward test");
        catalog.saveQuest("reward_full",renamed,catalog.revision(),refs,store.activeQuestPlayers("reward_full"));
        check(catalog.definition("reward_full").title().equals("Renamed reward test"), "Text-only save was not applied");
        var archived = catalog.rawQuests().getAsJsonObject("reward_full").deepCopy();
        archived.addProperty("active",false);
        catalog.saveQuest("reward_full",archived,catalog.revision(),refs,store.activeQuestPlayers("reward_full"));
        check(!catalog.definition("reward_full").active(), "Archive toggle was not applied");
        check(active("reward_full"), "Archiving removed an active player's quest");
        check(catalog.voiceEntries().stream().anyMatch(v -> v.get("slot").equals("offer")), "Voice slots were not derived");
        System.out.println("Quest events, turn-in atomicity, admin locking and archive passed");
    }

    private JsonObject alternate(String quest, int objectiveCount) {
        var copy = catalog.rawQuests().getAsJsonObject(quest).deepCopy();
        copy.getAsJsonArray("objectives").get(0).getAsJsonObject().addProperty("count",objectiveCount);
        return copy;
    }

    @SuppressWarnings("unchecked")
    private Battle wildlife() throws Exception {
        var population = MonsterPopulation.load(world,directory).get("town");
        var layout = population.editorLayout();
        var settings = (Map<String,MonsterPopulation.Settings>)layout.get("settings");
        check(population.snapshot().isEmpty(), "Starter wildlife must wait for editor placement");
        var sites = new HashMap<String,double[][]>();
        int i=0;
        for(var key:List.of("bee","bear","bear_cub")) {
            check(settings.get(key).aggro()==0, "Passive default "+key);
            settings.put(key,new MonsterPopulation.Settings(1,0,2,1));
            sites.put(key,new double[][]{{.25, -30.25-3*i++}});
        }
        population.saveLayout(new MonsterPopulation.Layout((String)layout.get("revision"),sites,Map.of(),settings));
        population = MonsterPopulation.load(world,directory).get("town");
        check(population.snapshot().size()==3, "Saved starter sites");
        var battle = new Battle(world,"town",population);
        var hero = new Battle.Hero(id,bag);
        battle.heroes.put(id,hero);
        battle.step(0);
        for(var mob:battle.mobs.values()) {
            var p=mob.point;
            world.despawn(id);
            world.restore(id,"town",new MovementState.Location(p,p,0));
            int other=id+1;
            world.restore(other,"town",new MovementState.Location(p,p,0));
            var players=List.of(world.snapshot(other),world.snapshot(id));
            long tick=battle.now+100;
            population.advance(tick,players);
            battle.step(tick);
            check(mob.target==0 && mob.impact==0,"Aggro on proximity "+mob.species);
            battle.hit(hero,mob,1);
            population.advance(tick+5,players);
            battle.step(tick+5);
            check(mob.target==id && mob.impact>tick,"No retaliation "+mob.species);
            int before=hero.hp;
            long impact=mob.impact;
            battle.step(impact-5);
            check(hero.hp==before,"Early damage");
            battle.step(impact);
            check(hero.hp<before,"Missing impact "+mob.species);
            population.advance(impact+100,List.of(world.snapshot(other)));
            battle.step(impact+100);
            check(mob.target==0,"Retargeted bystander");
            world.despawn(other);
        }
        return battle;
    }

    private void kill(Battle battle,String species) {
        var mob=battle.mobs.values().stream().filter(m->species.equals(m.species)).findFirst().orElseThrow();
        battle.hit(battle.heroes.get(id),mob,10000);
        drain();
        battle.population.advance(battle.now+105,List.of());
        battle.step(battle.now+105);
    }

    private void starter() throws Exception {
        var live = QuestCatalog.load(Path.of("../data/quests.json"));
        bag = new InventoryService(id,world,store,live,queue::enqueue);
        check(ready("joining_the_world") && view().getAsJsonArray("available").isEmpty(), "First arrival");
        complete("joining_the_world",105);
        var q = bag.quests();
        check(q.accept("bottled_thunder",1014)!=null, "Skipped Jernej");
        check(q.accept("bee_venom",1009)==null && q.accept("bottled_thunder",1014)==null,"Start extractor");
        var point = world.snapshot(id).position();
        bag.gather("ore",3,point); drain();
        check(!ready("bottled_thunder"), "Uncollected ore");
        pickup();
        complete("bottled_thunder",1014);
        check(count("ore")==0 && count("venom_extractor")==1, "Extractor exchange");
        var animals=wildlife();
        for (int i=0;i<9;i++) kill(animals,"bee");
        check(!ready("bee_venom"), "Nine bees");
        bag = new InventoryService(id,world,store,live,queue::enqueue);
        q = bag.quests();
        animals.heroes.put(id,new Battle.Hero(id,bag));
        kill(animals,"bee");
        world.despawn(id);
        world.spawn(id,"town");
        complete("bee_venom",1009);
        check(completed("bee_venom") && count("venom_extractor")==0, "Return extractor");
        q.accept("tommy_meaning",1010);
        for(int npc:new int[]{1014,1013,1012,1011,1009}) talk(npc);
        complete("tommy_meaning",1010);
        q.accept("sawmill_logs",1012);
        bag.gather("wood_log",12,point); drain(); pickup();
        check(!ready("sawmill_logs"), "Short delivery");
        bag.gather("wood_log",8,point); drain(); pickup();
        complete("sawmill_logs",1013);
        q.accept("crag_pass",1008);
        kill(animals,"bear_cub");
        for(int i=0;i<2;i++) kill(animals,"bear");
        check(!ready("crag_pass"), "Cub counted as an adult");
        kill(animals,"bear");
        complete("crag_pass",1008);
        q.accept("first_savings",105); talk(103); complete("first_savings",103);
        check(completed("first_savings") && completed("crag_pass") && completed("tommy_meaning")
                && completed("sawmill_logs") && count("wood_log")==0 && inventoryState().get("gold").getAsInt()==180,
                "Starter rewards");
        System.out.println("Starter quest chains passed");
    }

    private void pickup() throws Exception {
        var result = bag.request("{\"action\":\"pickup_nearby\",\"rev\":"+inventoryState().get("rev").getAsLong()+"}");
        check(result.isEmpty(), result);
    }

    public static void main(String[] args) throws Exception {
        var test = new QuestTest();
        try { if (args.length>0 && args[0].equals("--starter")) test.starter(); else test.run(); }
        finally {
            try (var files = Files.walk(test.directory)) {
                files.sorted(Comparator.reverseOrder()).forEach(path -> {
                    try { Files.deleteIfExists(path); } catch (Exception ignored) { }
                });
            }
        }
    }
}
