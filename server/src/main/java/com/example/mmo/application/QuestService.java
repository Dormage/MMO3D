package com.example.mmo.application;

import com.example.mmo.persistence.PlayerStore;
import com.google.gson.*;
import com.google.gson.reflect.TypeToken;
import java.lang.reflect.Type;
import java.sql.SQLException;
import java.util.*;

/** Player quest state and the rules around it. Events, not this service, ask it to change state. */
public final class QuestService {
    public enum Cause { KILL, GATHER, CRAFT, TALK, QUEST }
    private static final Gson JSON = new Gson();
    private static final Type COUNTS = new TypeToken<Map<String,Integer>>() {}.getType();

    private static final class Progress {
        String state = "active";
        Map<String,Integer> counts = new LinkedHashMap<>();
        long completedAt;
    }

    private final InventoryService bag;
    private final PlayerStore store;
    private final QuestCatalog catalog;
    private final Map<String,Progress> states = new LinkedHashMap<>();
    private long version;
    private String message = "";

    QuestService(InventoryService bag, PlayerStore store, QuestCatalog catalog) {
        this.bag = bag;
        this.store = store;
        this.catalog = catalog;
        try {
            for (var row : store.quests(bag.characterId())) {
                var progress = new Progress();
                progress.state = row.state(); progress.completedAt = row.completedAt() == null ? 0 : row.completedAt();
                Map<String,Integer> counts = JSON.fromJson(row.progress(), COUNTS);
                if (counts != null) progress.counts = new LinkedHashMap<>(counts);
                states.put(row.questId(), progress);
            }
            var welcome = catalog.definition("joining_the_world");
            if (welcome != null && Boolean.TRUE.equals(welcome.active()) && !states.containsKey("joining_the_world")) {
                var joined = new Progress();
                joined.counts.put("arrival", 1);
                if (store.acceptQuest(bag.characterId(), "joining_the_world", JSON.toJson(joined.counts),
                        catalog.revision(), System.currentTimeMillis())) states.put("joining_the_world", joined);
            }
        } catch (SQLException e) { throw new IllegalStateException("Could not load quests", e); }
    }

    QuestCatalog catalog() { return catalog; }
    public String stamp() { return catalog.revision() + ":" + version; }
    public void reject(String reason) { message = reason == null ? "Quest unavailable." : reason; version++; }

    public synchronized String accept(String questId, int npc) {
        var def = catalog.definition(questId);
        if (def == null) return "Unknown quest.";
        var region = bag.region();
        if (def.giver() == null || def.giver().npc() != npc || !Objects.equals(def.giver().region(), region))
            return "Visit the quest giver.";
        var existing = states.get(questId);
        if (existing != null) return "completed".equals(existing.state) ? "You have already completed that quest." : "You already have that quest.";
        if (!Boolean.TRUE.equals(def.active())) return "That quest is no longer offered.";
        if (!prerequisitesMet(def)) return "You have not unlocked that quest.";
        try {
            if (!store.acceptQuest(bag.characterId(), questId, "{}", catalog.revision(), System.currentTimeMillis()))
                return "That quest is unavailable.";
            states.put(questId, new Progress());
            version++;
            return null;
        } catch (SQLException e) { e.printStackTrace(); return "Quest save failed."; }
    }

    public synchronized String complete(String questId, int npc) {
        var def = catalog.definition(questId);
        var current = states.get(questId);
        if (def == null || current == null || !"active".equals(current.state)) return "That quest is not active.";
        var region = bag.region();
        if (def.turnin() == null || def.turnin().npc() != npc || !Objects.equals(def.turnin().region(), region))
            return "Visit the quest turn-in.";
        if (!ready(def, current)) return "You have not finished that quest yet.";
        var next = bag.copyState();
        try {
            for (var objective : def.objectives()) {
                boolean collect = "collect".equals(objective.type()) && !Boolean.FALSE.equals(objective.consume());
                boolean deliver = "deliver".equals(objective.type()) && objective.item() != null;
                if (!collect && !deliver) continue;
                InventoryService.consume(next, objective.item(), objective.tier() == null ? 0 : objective.tier(),
                        QuestCatalog.requiredCount(objective), objective.tier() == null);
            }
            var rewards = def.rewards();
            if (next.gold > Long.MAX_VALUE - rewards.gold()) throw new IllegalArgumentException("Gold reward is too large.");
            next.gold += rewards.gold();
            if (rewards.items() != null) for (var reward : rewards.items()) {
                int tier = reward.tier() == null ? 1 : reward.tier();
                InventoryService.store(next.slots, next.mint(reward.key(), tier, reward.count()), InventoryService.BAG);
            }
            long now = System.currentTimeMillis();
            bag.finishQuest(next, questId, JSON.toJson(current.counts), catalog.revision(), now);
            current.state = "completed"; current.completedAt = now;
            version++;
            return null;
        } catch (IllegalArgumentException e) { return e.getMessage(); }
        catch (SQLException e) { e.printStackTrace(); return "Quest save failed."; }
    }

    public synchronized void progress(Cause cause, String target, Integer tier) {
        progress(cause, target, tier, 1);
    }

    public synchronized void progress(Cause cause, String target, Integer tier, int quantity) {
        if (target == null || quantity <= 0) return;
        var region = bag.region();
        boolean any = false;
        for (var entry : states.entrySet()) {
            var current = entry.getValue();
            if (!"active".equals(current.state)) continue;
            var def = catalog.definition(entry.getKey());
            if (def == null) continue;
            boolean changed = false;
            if (cause == Cause.QUEST) {
                changed = def.objectives().stream().anyMatch(o -> "quest".equals(o.type()) && target.equals(o.quest()));
            } else {
                for (int i = 0; i < def.objectives().size(); i++) {
                    var objective = def.objectives().get(i);
                    if (def.ordered() && i > 0 && !objectiveComplete(def.objectives().get(i - 1), current, region)) break;
                    if (objectiveComplete(objective, current, region)) continue;
                    if (def.ordered() && !matches(cause, objective, target, tier, region)) break;
                    if (!"collect".equals(objective.type()) && matches(cause, objective, target, tier, region)) {
                        if ("deliver".equals(objective.type()) && objective.item() != null
                                && bag.countItem(objective.item(), objective.tier()) < QuestCatalog.requiredCount(objective)) {
                            if (def.ordered()) break;
                            continue;
                        }
                        int before = current.counts.getOrDefault(objective.id(), 0);
                        int after = Math.min(QuestCatalog.requiredCount(objective), before + quantity);
                        if (after != before) { current.counts.put(objective.id(), after); changed = true; }
                        if (def.ordered()) break;
                    } else if (def.ordered()) break;
                }
            }
            if (!changed) continue;
            try {
                store.saveQuestProgress(bag.characterId(), entry.getKey(), JSON.toJson(current.counts), catalog.revision(), System.currentTimeMillis());
                any = true;
            } catch (SQLException e) { e.printStackTrace(); message = "Quest save failed."; }
        }
        if (any) version++;
    }

    /** Bag commits affect collect counts and deliver readiness. */
    public void touchInventory() {
        boolean affected = false;
        for (var entry : states.entrySet()) {
            if (!"active".equals(entry.getValue().state)) continue;
            var def = catalog.definition(entry.getKey());
            if (def == null) continue;
            if (def.objectives().stream().anyMatch(o -> "collect".equals(o.type())
                    || ("deliver".equals(o.type()) && o.item() != null))) { affected = true; break; }
        }
        if (affected) version++;
    }

    public synchronized String view() {
        var out = new LinkedHashMap<String,Object>();
        out.put("revision", catalog.revision());
        out.put("definitions", catalog.rawQuests());
        var available = new ArrayList<String>();
        for (var entry : catalog.definitions().entrySet()) {
            if (Boolean.TRUE.equals(entry.getValue().active()) && !states.containsKey(entry.getKey())
                    && prerequisitesMet(entry.getValue())) available.add(entry.getKey());
        }
        out.put("available", available);
        var views = new LinkedHashMap<String,Object>();
        for (var entry : states.entrySet()) {
            var def = catalog.definition(entry.getKey());
            if (def == null) continue;
            var current = entry.getValue();
            var state = new LinkedHashMap<String,Object>();
            state.put("state", current.state);
            state.put("ready", "completed".equals(current.state) || ready(def, current));
            if (current.completedAt > 0) state.put("completed_at", current.completedAt);
            var objectives = new LinkedHashMap<String,Object>();
            for (var objective : def.objectives()) {
                var row = new LinkedHashMap<String,Object>();
                int count = QuestCatalog.requiredCount(objective);
                row.put("count", count);
                row.put("progress", "completed".equals(current.state) ? count : progressValue(objective, current));
                row.put("complete", "completed".equals(current.state) || objectiveComplete(objective, current, bag.region()));
                objectives.put(objective.id(), row);
            }
            state.put("objectives", objectives);
            views.put(entry.getKey(), state);
        }
        out.put("states", views);
        out.put("message", message);
        message = "";
        return JSON.toJson(out);
    }

    private boolean prerequisitesMet(QuestCatalog.Definition def) {
        if (def.equals(catalog.definition("bottled_thunder")) && !states.containsKey("bee_venom")) return false;
        if (def.requires() == null) return true;
        for (var required : def.requires()) {
            var state = states.get(required);
            if (state == null || !"completed".equals(state.state)) return false;
        }
        return true;
    }

    private boolean ready(QuestCatalog.Definition def, Progress current) {
        if ("completed".equals(current.state)) return true;
        for (var objective : def.objectives())
            if (!objectiveComplete(objective, current, bag.region())) return false;
        return true;
    }

    private boolean objectiveComplete(QuestCatalog.Objective objective, Progress current, String region) {
        return switch (objective.type()) {
            case "collect" -> bag.countItem(objective.item(), objective.tier()) >= QuestCatalog.requiredCount(objective);
            case "quest" -> {
                var target = states.get(objective.quest());
                yield target != null && "completed".equals(target.state);
            }
            case "deliver" -> current.counts.getOrDefault(objective.id(), 0) >= QuestCatalog.requiredCount(objective)
                    && (objective.item() == null || bag.countItem(objective.item(), objective.tier())
                    >= QuestCatalog.requiredCount(objective));
            default -> current.counts.getOrDefault(objective.id(), 0) >= QuestCatalog.requiredCount(objective);
        };
    }

    private int progressValue(QuestCatalog.Objective objective, Progress current) {
        return switch (objective.type()) {
            case "collect" -> Math.min(QuestCatalog.requiredCount(objective), bag.countItem(objective.item(), objective.tier()));
            case "quest" -> {
                var target = states.get(objective.quest());
                yield target != null && "completed".equals(target.state) ? 1 : 0;
            }
            default -> Math.min(QuestCatalog.requiredCount(objective), current.counts.getOrDefault(objective.id(), 0));
        };
    }

    private boolean matches(Cause cause, QuestCatalog.Objective objective, String target, Integer tier, String region) {
        return switch (cause) {
            case KILL -> "kill".equals(objective.type()) && target.equals(objective.monster())
                    && (objective.region() == null || objective.region().equals(region));
            case GATHER -> "gather".equals(objective.type()) && target.equals(objective.resource())
                    && (objective.region() == null || objective.region().equals(region));
            case CRAFT -> "craft".equals(objective.type()) && target.equals(objective.item())
                    && (objective.tier() == null || objective.tier().equals(tier));
            case TALK -> ("talk".equals(objective.type()) || "deliver".equals(objective.type()))
                    && objective.to() != null && target.equals(String.valueOf(objective.to().npc()))
                    && Objects.equals(objective.to().region(), region);
            case QUEST -> false;
        };
    }
}
