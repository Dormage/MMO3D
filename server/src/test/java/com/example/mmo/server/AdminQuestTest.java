package com.example.mmo.server;

import com.example.mmo.application.MovementDispatcher;
import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.server.event.EventMetricsService;
import com.google.gson.*;
import java.lang.reflect.Field;
import java.net.URI;
import java.net.http.*;
import java.nio.file.*;
import java.util.*;

public final class AdminQuestTest {
    private static final Gson JSON = new Gson();
    private static final HttpRequest.BodyPublisher NO_BODY = HttpRequest.BodyPublishers.noBody();

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private record Reply(int status, String type, String body) {
        JsonObject json() { return JsonParser.parseString(body).getAsJsonObject(); }
    }

    private static Reply get(int port, String path) throws Exception {
        return send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + path)).GET().build());
    }

    private static Reply send(HttpRequest request) throws Exception {
        var response = HttpClient.newHttpClient().send(request, HttpResponse.BodyHandlers.ofString());
        return new Reply(response.statusCode(), response.headers().firstValue("Content-Type").orElse(""), response.body());
    }

    private static Reply post(int port, String path, String body) throws Exception {
        return send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + path))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(body)).build());
    }

    public static void main(String[] args) throws Exception {
        var directory = Files.createTempDirectory(Path.of("build"), "admin-quest-");
        var questFile = directory.resolve("quests.json");
        Files.copy(Path.of("../data/quests.json"), questFile);
        System.setProperty("mmo.quests", questFile.toString());
        var store = new PlayerStore(directory.resolve("db.sqlite"));
        Map<String, NavigationMap> maps = new LinkedHashMap<>();
        for (String region : Regions.ALL) maps.put(region, NavigationMap.load(Path.of("maps", region + ".nav")));
        var world = new World(maps);
        var loop = new GameLoop(new com.example.mmo.server.event.ServerEventContext(world));
        var metrics = new EventMetricsService();
        var dispatcher = new MovementDispatcher(loop, world, store);
        var admin = new LocalAdminServer(dispatcher, store, metrics, directory.resolve("db.sqlite"), 19299);
        loop.addTickListener(dispatcher);
        try {
            loop.start();
            admin.start();
            var portField = LocalAdminServer.class.getDeclaredField("port");
            portField.setAccessible(true);
            int port = (int) portField.get(admin);

            var catalog = get(port, "/api/quests");
            check(catalog.status() == 200, "Quest catalog HTTP " + catalog.status());
            var data = catalog.json();
            int revision = data.get("revision").getAsInt();
            check(data.getAsJsonObject("quests").has("wolf_pelts_for_hunter"), "Migrated Hunter quest missing");
            check(!data.getAsJsonArray("npcs").isEmpty(), "NPC selector data missing");
            check(data.getAsJsonArray("items").toString().contains("straight_guard"), "Item selector data missing");
            check(data.getAsJsonArray("monsters").toString().contains("prismarch"), "Monster selector data missing");
            check(data.getAsJsonArray("resources").toString().contains("wood"), "Resource selector data missing");
            check(data.getAsJsonArray("voice").size() >= 4, "Voice slots missing");
            var script = get(port, "/admin/quests.js");
            check(script.status() == 200 && script.type().startsWith("application/javascript"), "Quest editor script not served");
            check(script.body().contains("questFromForm"), "Quest editor script content missing: " + script.body().length() + " " + script.body().substring(0, Math.min(120, script.body().length())));

            var created = data.getAsJsonObject("quests").getAsJsonObject("wolf_pelts_for_hunter").deepCopy();
            created.addProperty("title", "Admin Test Quest");
            var saved = post(port, "/api/quests/save", JSON.toJson(Map.of(
                    "id", "admin_test_quest", "revision", revision, "quest", created)));
            check(saved.status() == 200, "Admin save HTTP " + saved.status() + " " + saved.body());
            check(saved.json().get("revision").getAsInt() == revision + 1, "Admin save did not bump revision");

            var after = get(port, "/api/quests").json();
            check(after.get("revision").getAsInt() == revision + 1, "Live catalog did not advance");
            check(after.getAsJsonObject("quests").getAsJsonObject("admin_test_quest").get("title").getAsString()
                    .equals("Admin Test Quest"), "Saved quest not in live catalog");
            check(Files.readString(questFile).contains("admin_test_quest"), "Saved quest not written to JSON");

            var stale = created.deepCopy();
            stale.addProperty("title", "Stale edit");
            var rejected = post(port, "/api/quests/save", JSON.toJson(Map.of(
                    "id", "admin_test_quest", "revision", revision, "quest", stale)));
            check(rejected.status() == 400 && rejected.json().get("error").getAsString().contains("Reload"),
                    "Stale revision did not return a clear 400: " + rejected.body());

            var blank = created.deepCopy();
            blank.addProperty("title", "");
            var invalid = post(port, "/api/quests/save", JSON.toJson(Map.of(
                    "id", "blank_title", "revision", revision + 1, "quest", blank)));
            check(invalid.status() == 400 && invalid.json().get("error").getAsString().contains("title"),
                    "Invalid title did not return a clear 400: " + invalid.body());

            var badRef = created.deepCopy();
            badRef.getAsJsonArray("objectives").get(0).getAsJsonObject().addProperty("item", "not_a_real_item");
            var unknown = post(port, "/api/quests/save", JSON.toJson(Map.of(
                    "id", "bad_reference", "revision", revision + 1, "quest", badRef)));
            check(unknown.status() == 400 && unknown.json().get("error").getAsString().contains("Unknown item"),
                    "Unknown reference did not return a clear 400: " + unknown.body());

            var finalCatalog = get(port, "/api/quests").json();
            check(finalCatalog.get("revision").getAsInt() == revision + 1, "Failed saves changed the revision");
            check(!finalCatalog.getAsJsonObject("quests").has("blank_title")
                    && !finalCatalog.getAsJsonObject("quests").has("bad_reference"), "Failed saves entered the catalog");
            System.out.println("Admin quest catalog, save, validation and stale-revision checks passed");
        } finally {
            admin.close();
            loop.stop();
            dispatcher.shutdown();
            metrics.close();
            try (var files = Files.walk(directory)) {
                files.sorted(Comparator.reverseOrder()).forEach(path -> {
                    try { Files.deleteIfExists(path); } catch (Exception ignored) { }
                });
            }
        }
    }
}
