package com.example.mmo.application;

import com.example.mmo.game.Regions;
import com.google.gson.*;
import com.google.gson.reflect.TypeToken;
import java.io.IOException;
import java.lang.reflect.Type;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/** One validated, hot-reloadable quest library. Player state lives in character_quests. */
public final class QuestCatalog {
    public static final Path RUNTIME_VOICE = Path.of("../assets/audio");
    public static final Path SOURCE_VOICE = Path.of("../voice_source");
    private static final Gson JSON = new Gson();
    private static final Gson PRETTY = new GsonBuilder().setPrettyPrinting().create();
    private static final Type DEFINITIONS = new TypeToken<Map<String,Definition>>() {}.getType();
    private static QuestCatalog shared;

    public record NpcRef(String region, Integer npc) {
        public String key() { return region + ":" + npc; }
    }
    public record Dialogue(String text) {}
    public record DialogueSet(Dialogue offer, Dialogue progress, Dialogue turnin, Dialogue done) {}
    public record RewardItem(String key, Integer tier, int count) {}
    public record Rewards(long gold, List<RewardItem> items) {}
    public record Objective(String id, String type, String label, String item, Integer tier, Integer count,
                            Boolean consume, String monster, String resource, String region, NpcRef to,
                            String quest, Dialogue dialogue) {}
    public record Definition(String title, String summary, Boolean active, NpcRef giver, NpcRef turnin,
                             List<String> requires, boolean ordered, List<Objective> objectives,
                             Rewards rewards, DialogueSet dialogue) {}
    public record Refs(Set<String> npcs, Set<String> items, Set<String> monsters) {}

    private final Path file;
    private volatile JsonObject root = new JsonObject();
    private volatile Map<String,Definition> definitions = Map.of();
    private volatile int revision;

    private QuestCatalog(Path file) throws IOException {
        this.file = file;
        reload();
    }

    public static QuestCatalog load(Path file) throws IOException { return new QuestCatalog(file); }

    public static QuestCatalog shared() {
        var current = shared;
        if (current == null) synchronized (QuestCatalog.class) {
            if (shared == null) try {
                shared = new QuestCatalog(Path.of(System.getProperty("mmo.quests", "../data/quests.json")));
            } catch (IOException e) { throw new IllegalStateException("Missing quest catalog", e); }
            current = shared;
        }
        return current;
    }

    private void reload() throws IOException {
        var next = JsonParser.parseString(Files.readString(file)).getAsJsonObject();
        validate(next, null);
        install(next);
    }

    private void install(JsonObject next) {
        root = next.deepCopy();
        definitions = JSON.fromJson(root.getAsJsonObject("quests"), DEFINITIONS);
        revision = root.get("revision").getAsInt();
    }

    public int revision() { return revision; }
    public Map<String,Definition> definitions() { return definitions; }
    public Definition definition(String id) { return definitions.get(id); }
    public JsonObject rawQuests() { return root.getAsJsonObject("quests").deepCopy(); }

    public static int requiredCount(Objective objective) {
        return objective.count() == null ? 1 : objective.count();
    }

    public static int requiredTier(RewardItem item) {
        return item.tier() == null ? 1 : item.tier();
    }

    public static String voicePath(String quest, String slot) {
        return "quests/" + quest + "/" + slot + ".ogg";
    }

    /** Queue voice slots and the files expected for each recording. */
    public List<Map<String,Object>> voiceEntries() {
        var entries = new ArrayList<Map<String,Object>>();
        for (var entry : definitions.entrySet()) {
            var id = entry.getKey();
            var quest = entry.getValue();
            addVoice(entries, id, "offer", quest.giver(), quest.dialogue().offer());
            addVoice(entries, id, "progress", quest.giver(), quest.dialogue().progress());
            addVoice(entries, id, "turnin", quest.turnin(), quest.dialogue().turnin());
            addVoice(entries, id, "done", quest.turnin(), quest.dialogue().done());
            for (var objective : quest.objectives()) {
                if (objective.dialogue() == null) continue;
                addVoice(entries, id, "objective_" + objective.id(), objective.to(), objective.dialogue());
            }
        }
        return entries;
    }

    private static void addVoice(List<Map<String,Object>> entries, String quest, String slot,
                                 NpcRef speaker, Dialogue dialogue) {
        var relative = voicePath(quest, slot);
        var row = new LinkedHashMap<String,Object>();
        row.put("quest", quest); row.put("slot", slot); row.put("speaker", speaker); row.put("text", dialogue.text());
        row.put("runtime", relative);
        row.put("source", relative.replace(".ogg", ".wav"));
        row.put("runtime_present", Files.isRegularFile(RUNTIME_VOICE.resolve(relative)));
        row.put("source_present", Files.isRegularFile(SOURCE_VOICE.resolve(relative.replace(".ogg", ".wav"))));
        entries.add(row);
    }

    /** Check content references against catalogs that only the running server knows. */
    public void validateReferences(Refs refs) {
        validate(root, Objects.requireNonNull(refs));
    }

    /** Save one quest atomically and swap the live catalog. */
    public synchronized Map<String,Object> saveQuest(String id, JsonObject quest, int expectedRevision,
                                                      Refs refs, int activePlayers) throws IOException {
        if (expectedRevision != revision) throw new IllegalArgumentException("Quest library changed. Reload and try again.");
        if (quest == null) throw new IllegalArgumentException("Missing quest.");
        var candidate = root.deepCopy();
        var quests = candidate.getAsJsonObject("quests");
        boolean existing = definitions.containsKey(id);
        if (quests.has(id) && !existing) throw new IllegalArgumentException("Quest already exists.");
        if (!existing) {
            var fresh = JSON.fromJson(quest, Definition.class);
            validateDefinition(id, fresh, definitions);
        }
        quests.add(id, quest.deepCopy());
        candidate.addProperty("revision", revision + 1);
        validate(candidate, refs);
        if (existing && activePlayers > 0) {
            var oldSignature = signature(definitions.get(id));
            var newSignature = signature(JSON.fromJson(quests.get(id), Definition.class));
            if (!oldSignature.equals(newSignature))
                throw new IllegalArgumentException("Players have this quest active. Edit dialogue/text, or archive it and create a new quest.");
        }
        Files.createDirectories(file.toAbsolutePath().getParent());
        var temp = file.resolveSibling(file.getFileName() + ".tmp");
        Files.writeString(temp, PRETTY.toJson(candidate) + System.lineSeparator(), StandardCharsets.UTF_8);
        try { Files.move(temp, file, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE); }
        catch (AtomicMoveNotSupportedException unsupported) { Files.move(temp, file, StandardCopyOption.REPLACE_EXISTING); }
        install(candidate);
        return Map.of("ok", true, "revision", revision);
    }

    private static String signature(Definition def) {
        var objectives = def.objectives() == null ? List.<Objective>of() : def.objectives().stream()
                .map(o -> new Objective(o.id(), o.type(), null, o.item(), o.tier(), o.count(), o.consume(), o.monster(),
                        o.resource(), o.region(), o.to(), o.quest(), null)).toList();
        var normalized = new Definition(null, null, null, def.giver(), def.turnin(), def.requires(), def.ordered(),
                objectives, def.rewards(), null);
        return JSON.toJson(normalized);
    }

    private static void validate(JsonObject root, Refs refs) {
        if (root == null || !root.has("schema") || root.get("schema").getAsInt() != 1)
            throw new IllegalArgumentException("Quest schema must be version 1.");
        if (!root.has("revision") || root.get("revision").getAsInt() < 0)
            throw new IllegalArgumentException("Quest revision is missing.");
        if (!root.has("quests") || !root.get("quests").isJsonObject())
            throw new IllegalArgumentException("Quest library needs a quests object.");
        Map<String,Definition> all = JSON.fromJson(root.get("quests"), DEFINITIONS);
        if (all == null || all.isEmpty()) throw new IllegalArgumentException("Add at least one quest.");
        for (var entry : all.entrySet()) validateDefinition(entry.getKey(), entry.getValue(), all);
        checkCycles(all);
        if (refs != null) checkReferences(all, refs);
    }

    private static void validateDefinition(String id, Definition def, Map<String,Definition> all) {
        if (id == null || !id.matches("[a-z0-9_]{1,64}")) throw new IllegalArgumentException("Quest IDs use lower-case letters, numbers and underscores.");
        if (def == null) throw new IllegalArgumentException("Quest " + id + " is empty.");
        text("Quest title", def.title(), 120);
        text("Quest summary", def.summary(), 500);
        if (def.active() == null) throw new IllegalArgumentException("Quest " + id + " needs active true or false.");
        npc("Quest giver", def.giver());
        npc("Quest turn-in", def.turnin());
        if (def.requires() == null) throw new IllegalArgumentException("Quest " + id + " needs a requires list.");
        for (var required : def.requires()) {
            if (Objects.equals(required, id) || !all.containsKey(required))
                throw new IllegalArgumentException("Unknown prerequisite: " + required);
        }
        if (def.objectives() == null || def.objectives().isEmpty()) throw new IllegalArgumentException("Quest " + id + " needs objectives.");
        if (def.objectives().size() > 20) throw new IllegalArgumentException("A quest can have at most 20 objectives.");
        var seen = new HashSet<String>();
        for (var o : def.objectives()) {
            if (o == null || o.id() == null || !o.id().matches("[a-z0-9_]{1,48}") || !seen.add(o.id()))
                throw new IllegalArgumentException("Objective IDs must be unique lower-case names.");
            text("Objective label", o.label(), 160);
            if (o.type() == null) throw new IllegalArgumentException("Objective " + o.id() + " needs a type.");
            switch (o.type()) {
                case "collect" -> {
                    item(o.id(), o.item(), o.tier(), true); positive(o.count(), "Collect count");
                }
                case "kill" -> {
                    required(o.monster(), "Kill objective needs a monster."); positive(o.count(), "Kill count"); region(o.region());
                }
                case "deliver" -> {
                    npc("Deliver target", o.to());
                    if (o.item() != null) item(o.id(), o.item(), o.tier(), true);
                    if (o.count() != null) positive(o.count(), "Deliver count");
                }
                case "craft" -> {
                    item(o.id(), o.item(), o.tier(), true); positive(o.count(), "Craft count");
                }
                case "gather" -> {
                    if (!Set.of("wood", "ore").contains(o.resource())) throw new IllegalArgumentException("Gather resource must be wood or ore.");
                    positive(o.count(), "Gather count"); region(o.region());
                }
                case "talk" -> npc("Talk target", o.to());
                case "quest" -> {
                    if (o.quest() == null || Objects.equals(o.quest(), id) || !all.containsKey(o.quest()))
                        throw new IllegalArgumentException("Quest objective must target another quest.");
                }
                default -> throw new IllegalArgumentException("Unknown objective type: " + o.type());
            }
            if (o.dialogue() != null) {
                if (!Set.of("talk", "deliver").contains(o.type())) throw new IllegalArgumentException("Only talk and deliver objectives can have dialogue.");
                dialogue("Objective dialogue", o.dialogue());
            }
        }
        if (def.rewards() == null) throw new IllegalArgumentException("Quest " + id + " needs rewards.");
        if (def.rewards().gold() < 0 || def.rewards().gold() > 1_000_000) throw new IllegalArgumentException("Gold reward is outside the supported range.");
        var rewards = def.rewards().items() == null ? List.<RewardItem>of() : def.rewards().items();
        if (rewards.size() > 20) throw new IllegalArgumentException("A quest can give at most 20 item stacks.");
        for (var reward : rewards) {
            if (reward == null) throw new IllegalArgumentException("Reward item is empty.");
            required(reward.key(), "Reward item needs a key.");
            positive(reward.count(), "Reward count");
            tier(reward.tier());
        }
        if (def.dialogue() == null) throw new IllegalArgumentException("Quest " + id + " needs all four dialogue phases.");
        dialogue("Offer dialogue", def.dialogue().offer());
        dialogue("Progress dialogue", def.dialogue().progress());
        dialogue("Turn-in dialogue", def.dialogue().turnin());
        dialogue("Done dialogue", def.dialogue().done());
    }

    private static void checkCycles(Map<String,Definition> all) {
        var visiting = new HashSet<String>();
        var done = new HashSet<String>();
        for (var id : all.keySet()) visit(id, all, visiting, done);
    }

    private static void visit(String id, Map<String,Definition> all, Set<String> visiting, Set<String> done) {
        if (done.contains(id)) return;
        if (!visiting.add(id)) throw new IllegalArgumentException("Quest prerequisites form a cycle at " + id + ".");
        var def = all.get(id);
        if (def != null && def.requires() != null) for (var required : def.requires()) visit(required, all, visiting, done);
        visiting.remove(id);
        done.add(id);
    }

    private static void checkReferences(Map<String,Definition> all, Refs refs) {
        for (var entry : all.entrySet()) {
            var def = entry.getValue();
            ref(refs.npcs(), def.giver(), "NPC");
            ref(refs.npcs(), def.turnin(), "NPC");
            for (var o : def.objectives()) {
                if (o.to() != null) ref(refs.npcs(), o.to(), "NPC");
                if (Set.of("collect", "deliver", "craft").contains(o.type()) && o.item() != null && !refs.items().contains(o.item()))
                    throw new IllegalArgumentException("Unknown item: " + o.item());
                if ("kill".equals(o.type()) && !refs.monsters().contains(o.monster()))
                    throw new IllegalArgumentException("Unknown monster: " + o.monster());
            }
            for (var reward : def.rewards().items() == null ? List.<RewardItem>of() : def.rewards().items())
                if (!refs.items().contains(reward.key())) throw new IllegalArgumentException("Unknown reward item: " + reward.key());
        }
    }

    private static void ref(Set<String> known, NpcRef ref, String kind) {
        if (ref == null || !known.contains(ref.key())) throw new IllegalArgumentException("Unknown " + kind + ": " + (ref == null ? "none" : ref.key()));
    }

    private static void npc(String label, NpcRef ref) {
        if (ref == null || ref.region() == null || !Regions.ALL.contains(ref.region()) || ref.npc() == null || ref.npc() <= 0)
            throw new IllegalArgumentException(label + " needs a region and NPC.");
    }

    private static void item(String objective, String key, Integer tier, boolean required) {
        if (required && (key == null || key.isBlank())) throw new IllegalArgumentException("Objective " + objective + " needs an item.");
        if (key != null && !key.matches("[a-z0-9_]{1,64}")) throw new IllegalArgumentException("Invalid item key: " + key);
        if (tier != null && (tier < 1 || tier > 6)) throw new IllegalArgumentException("Item tier must be 1–6.");
    }

    private static void tier(Integer tier) { if (tier != null && (tier < 1 || tier > 6)) throw new IllegalArgumentException("Item tier must be 1–6."); }
    private static void region(String region) { if (region != null && !Regions.ALL.contains(region)) throw new IllegalArgumentException("Unknown region: " + region); }
    private static void positive(Integer count, String label) { if (count == null || count < 1 || count > 999) throw new IllegalArgumentException(label + " must be 1–999."); }
    private static void required(String value, String message) { if (value == null || value.isBlank()) throw new IllegalArgumentException(message); }
    private static void text(String label, String value, int max) {
        if (value == null || value.isBlank() || value.length() > max) throw new IllegalArgumentException(label + " is required (max " + max + " characters).");
    }
    private static void dialogue(String label, Dialogue dialogue) {
        if (dialogue == null) throw new IllegalArgumentException(label + " is required.");
        text(label, dialogue.text(), 600);
        if (dialogue.text().indexOf('{') >= 0 || dialogue.text().indexOf('}') >= 0)
            throw new IllegalArgumentException(label + " cannot contain placeholders; it is recorded once.");
    }
}
