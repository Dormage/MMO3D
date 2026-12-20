package com.example.mmo.persistence;

import java.nio.file.*;
import java.util.*;

public final class QuestMigrationTest {
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        var directory = Files.createTempDirectory(Path.of("build"), "legacy-quests-");
        try {
            var file = directory.resolve("db.sqlite");
            var first = new PlayerStore(file);
            long account = first.authenticate("LegacyTester","sample",true);
            check(first.create(account,"Legacy","town"), "Character creation failed");
            int id = first.list(account).getFirst().id();
            try (var db = first.open()) {
                db.setAutoCommit(false);
                try (var insert = db.prepareStatement(
                        "INSERT INTO character_inventory(character_id,revision,snapshot) VALUES(?,1,?)")) {
                    insert.setInt(1,id);
                    insert.setString(2,"{\"rev\":1,\"gold\":0,\"bank_gold\":0,\"slots\":{},\"vault\":{},"
                            + "\"quests\":{\"wolf_pelts_for_hunter\":1,\"finished\":2,\"not_started\":0}}");
                    insert.executeUpdate();
                }
                try (var marker = db.createStatement()) {
                    marker.executeUpdate("DELETE FROM schema_migration WHERE name='legacy_quests'");
                }
                db.commit();
            }
            var second = new PlayerStore(file);
            var rows = second.quests(id);
            check(rows.size() == 2, "Expected one active and one completed legacy quest, got " + rows);
            var active = rows.stream().filter(row -> row.questId().equals("wolf_pelts_for_hunter")).findFirst().orElseThrow();
            check(active.state().equals("active") && active.definitionVersion() == 0 && active.completedAt() == null,
                    "Legacy active quest migrated incorrectly");
            var completed = rows.stream().filter(row -> row.questId().equals("finished")).findFirst().orElseThrow();
            check(completed.state().equals("completed") && completed.completedAt() != null,
                    "Legacy completed quest migrated incorrectly");
            check(new PlayerStore(file).quests(id).size() == 2, "Migration rerun duplicated quests");
            System.out.println("Legacy snapshot quest migration passed");
        } finally {
            try (var files = Files.walk(directory)) {
                files.sorted(Comparator.reverseOrder()).forEach(path -> {
                    try { Files.deleteIfExists(path); } catch (Exception ignored) { }
                });
            }
        }
    }
}
