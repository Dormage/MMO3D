package com.example.mmo.server;

import com.example.mmo.application.InventoryService;
import com.example.mmo.application.MovementDispatcher;
import com.example.mmo.game.Regions;
import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.server.event.EventMetricsService;
import com.google.gson.*;
import com.sun.net.httpserver.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.logging.Logger;

/** Loopback-only developer dashboard for the local MMO3D2 server. */
public final class LocalAdminServer implements AutoCloseable {
    private static final Logger LOG=Logger.getLogger(LocalAdminServer.class.getName());
    private static final Gson JSON=new GsonBuilder().serializeNulls().create();
    private static final long STARTED=System.nanoTime();
    private static final int BODY_LIMIT=65_536;
    private final MovementDispatcher dispatcher;
    private final PlayerStore store;
    private final EventMetricsService metrics;
    private final Path database;
    private final HttpServer server;
    private final ExecutorService executor;
    private final int port;

    public LocalAdminServer(MovementDispatcher dispatcher,PlayerStore store,EventMetricsService metrics,Path database,int port)
            throws IOException {
        if(port<1 || port>65535) throw new IllegalArgumentException("Dashboard port must be between 1 and 65535.");
        this.dispatcher=dispatcher; this.store=store; this.metrics=metrics; this.database=database.toAbsolutePath();
        HttpServer bound=null; IOException last=null;
        for(int candidate=port;candidate<=Math.min(65535,port+10);candidate++) {
            try { bound=HttpServer.create(new InetSocketAddress(InetAddress.getByName("127.0.0.1"),candidate),0); break; }
            catch(IOException error) { last=error; }
        }
        if(bound==null) throw last==null?new IOException("No local dashboard port is available."):last;
        server=bound; this.port=server.getAddress().getPort();
        executor=Executors.newFixedThreadPool(3,r->{var t=new Thread(r,"local-admin-http");t.setDaemon(true);return t;});
        server.setExecutor(executor);
        server.createContext("/admin",this::staticFile);
        server.createContext("/api/",this::api);
    }

    public int port() { return port; }

    public void start() {
        server.start();
        LOG.info("Local server dashboard available at http://localhost:"+port+"/admin");
    }

    private final WorldPreview preview = new WorldPreview();
    @Override public void close() {
        server.stop(0);
        preview.close();
        executor.shutdownNow();
    }

    private void staticFile(HttpExchange e) throws IOException {
        if(!e.getRequestMethod().equals("GET")) { send(e,405,Map.of("error","method not allowed")); return; }
        String path=e.getRequestURI().getPath();
        String file=switch(path) {
            case "/admin","/admin/" -> "index.html";
            case "/admin/admin.css" -> "admin.css";
            case "/admin/world.js" -> "world.js";
            case "/admin/market.js" -> "market.js";
            case "/admin/admin.js" -> "admin.js";
            case "/admin/quests.js" -> "quests.js";
            default -> null;
        };
        if(path.matches("/admin/monsters/[a-z0-9_]+[.]webp")) file=path.substring("/admin/".length());
        if(file==null) { send(e,404,Map.of("error","not found")); return; }
        Path resource=Path.of("src/main/resources/admin",file);
        if(!Files.isRegularFile(resource)) { send(e,404,Map.of("error","dashboard resource missing")); return; }
        byte[] bytes=Files.readAllBytes(resource);
        e.getResponseHeaders().set("Content-Type",file.endsWith(".webp")?"image/webp":file.endsWith(".html")?"text/html; charset=utf-8":file.endsWith(".css")?"text/css; charset=utf-8":"application/javascript; charset=utf-8");
        e.getResponseHeaders().set("Cache-Control","no-store");
        e.getResponseHeaders().set("X-Content-Type-Options","nosniff");
        e.getResponseHeaders().set("X-Frame-Options","DENY");
        e.getResponseHeaders().set("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:");
        e.sendResponseHeaders(200,bytes.length);
        try(var out=e.getResponseBody()){out.write(bytes);}
    }

    private void api(HttpExchange e) throws IOException {
        try {
            String path=e.getRequestURI().getPath();
            if(path.startsWith("/api/world/")) {
                var parts=path.substring("/api/world/".length()).split("/",-1);
                var region=parts[0];
                if(region.equals("regions") && parts.length==1) {
                    method(e,"GET"); send(e,200,dispatcher.editorRegions());
                } else if(!dispatcher.editorRegions().contains(region) || parts.length>2) {
                    send(e,404,Map.of("error","Unknown map"));
                } else if(parts.length==1) {
                    method(e,"GET"); send(e,200,dispatcher.editorMap(region));
                } else if(parts[1].equals("preview")) {
                    method(e,"POST");
                    if(!"application/json".equalsIgnoreCase(e.getRequestHeaders().getFirst("Content-Type")))
                        throw new IllegalArgumentException("Expected JSON.");
                    send(e,200,preview.request(region,body(e,524288)));
                } else if(parts[1].equals("live")) {
                    method(e,"GET"); send(e,200,dispatcher.editorLive(region));
                } else if(parts[1].equals("save") || parts[1].equals("resources") || parts[1].equals("npcs")) {
                    method(e,"POST");
                    if(!"application/json".equalsIgnoreCase(e.getRequestHeaders().getFirst("Content-Type")))
                        throw new IllegalArgumentException("Expected JSON.");
                    try {
                        if(parts[1].equals("npcs")) send(e,200,dispatcher.saveNpcs(region,JSON.fromJson(body(e,65536),com.example.mmo.game.NpcLayout.Draft.class)));
                        else if(parts[1].equals("resources")) send(e,200,dispatcher.saveResources(region,body(e,262144)));
                        else send(e,200,dispatcher.saveEditor(region,JSON.fromJson(body(e,262144),com.example.mmo.game.MonsterPopulation.Layout.class)));
                    } catch(JsonParseException bad) { throw new IllegalArgumentException("Invalid layout."); }
                } else send(e,404,Map.of("error","Unknown operation"));
                return;
            }
            switch(path) {
                case "/api/status" -> { method(e,"GET"); send(e,200,status()); }
                case "/api/metrics" -> { method(e,"GET"); send(e,200,metrics.snapshot()); }
                case "/api/players" -> { method(e,"GET"); send(e,200,dispatcher.dashboardPlayers()); }
                case "/api/monsters" -> { method(e,"GET"); send(e,200,dispatcher.dashboardMonsters()); }
                case "/api/accounts" -> { method(e,"GET"); send(e,200,accounts()); }
                case "/api/character" -> { method(e,"GET"); send(e,200,character(integer(query(e).get("id"),-1))); }
                case "/api/market" -> {
                    method(e,"GET");
                    var params=query(e);
                    send(e,200,store.market.dashboard(InventoryService.marketTypes(),InventoryService::marketType,
                            "all".equals(params.get("scope")),params.getOrDefault("search",""),
                            integer(params.get("offset"),0)));
                }
                case "/api/market/trends" -> {
                    method(e,"GET");
                    var params=query(e);
                    send(e,200,store.market.trends(params.getOrDefault("key",""),integer(params.get("tier"),0),
                            integer(params.get("hours"),24)));
                }
                case "/api/market/pricing" -> {
                    method(e,"POST");
                    requireJson(e);
                    var b=body(e);
                    store.market.configure(new com.example.mmo.persistence.BlackMarket.Pricing(
                            str(b,"group"),priceNumber(b,"tier"),priceNumber(b,"base"),priceNumber(b,"min"),
                            priceNumber(b,"max"),priceNumber(b,"dailyTarget"),number(b,"growth").doubleValue(),
                            priceNumber(b,"revision")),InventoryService::marketType);
                    send(e,200,Map.of("message","Pricing saved. New offers are live."));
                }
                case "/api/market/history" -> {
                    method(e,"GET");
                    var id=UUID.fromString(query(e).getOrDefault("id","")).toString();
                    var history=store.market.history(id);
                    if(history==null) send(e,404,Map.of("error","No tracked item with that UUID."));
                    else send(e,200,history);
                }
                case "/api/items" -> { method(e,"GET"); send(e,200,itemCatalog()); }
                case "/api/quests" -> { method(e,"GET"); send(e,200,dispatcher.questAdminData()); }
                case "/api/quests/save" -> {
                    method(e,"POST"); requireJson(e);
                    send(e,200,dispatcher.adminSaveQuest(JSON.fromJson(body(e,65536),JsonObject.class)));
                }
                case "/api/quest-voice" -> {
                    method(e,"GET");
                    var params=query(e);
                    var file=dispatcher.questVoiceFile(params.getOrDefault("quest",""),params.getOrDefault("slot",""));
                    if(file==null || !Files.isRegularFile(file)) { send(e,404,Map.of("error","voice recording not found")); return; }
                    sendFile(e,file,"audio/ogg");
                }
                case "/api/gold-ledger" -> { method(e,"GET"); send(e,200,store.dashboardLog("gold_ledger",integer(query(e).get("characterId"),0),100)); }
                case "/api/chat" -> {
                    method(e,"GET");
                    var params=query(e);
                    send(e,200,store.chatHistory(params.getOrDefault("channel",""),params.getOrDefault("user",""),
                            integer(params.get("before"),0)));
                }
                case "/api/action-log" -> { method(e,"GET"); send(e,200,store.dashboardLog("character_action_log",integer(query(e).get("characterId"),0),100)); }
                case "/api/create-account" -> createAccount(e);
                case "/api/give-item" -> giveItem(e);
                case "/api/give-gold" -> giveGold(e);
                case "/api/edit-item" -> editItem(e);
                default -> send(e,404,Map.of("error","not found"));
            }
        } catch (MethodError error) { send(e,405,Map.of("error",error.getMessage())); }
        catch (IllegalArgumentException error) { send(e,400,Map.of("error",safe(error.getMessage()))); }
        catch (TimeoutException error) { send(e,503,Map.of("error","game loop is busy; retry the dashboard action")); }
        catch (Exception error) { LOG.warning("Dashboard request failed: "+error.getClass().getSimpleName()+": "+safe(error.getMessage())); send(e,500,Map.of("error","dashboard request failed")); }
        finally { e.close(); }
    }

    private Map<String,Object> status() {
        var players=dispatcher.dashboardPlayers(); var mobs=dispatcher.dashboardMonsters();
        var regions=new ArrayList<Map<String,Object>>();
        for(String region:Regions.ALL) {
            long pc=players.stream().filter(p->region.equals(p.get("region"))).count();
            long mc=mobs.stream().filter(m->region.equals(m.get("region"))).count();
            regions.add(Map.of("region",region,"players",pc,"monsters",mc));
        }
        var summary=new LinkedHashMap<String,Object>();
        summary.put("uptime_seconds",(System.nanoTime()-STARTED)/1_000_000_000L);
        summary.put("simulation_tick",dispatcher.dashboardTick()); summary.put("online_players",players.size());
        summary.put("active_monsters",mobs.size()); summary.put("regions",Regions.ALL.size());
        summary.put("websocket_port",System.getProperty("mmo.port","8088")); summary.put("database",database.toString());
        summary.put("dashboard","localhost:"+port); summary.put("event_metrics",metrics.isEnabled()?"running":"disabled");
        return Map.of("summary",summary,"regions",regions,"updated_at",System.currentTimeMillis());
    }

    private List<Map<String,Object>> accounts() throws Exception {
        var online=new HashMap<Integer,Map<String,Object>>();
        for(var p:dispatcher.dashboardPlayers()) online.put(((Number)p.get("character_id")).intValue(),p);
        var rows=store.dashboardCharacters();
        for(var row:rows) {
            int id=((Number)row.get("character_id")).intValue(); var live=online.get(id);
            row.put("online",live!=null);
            if(live!=null) { row.put("region",live.get("region")); row.put("x",live.get("x")); row.put("z",live.get("z")); row.put("height",live.get("height")); row.put("gold",live.get("gold")); row.put("bank_gold",live.get("bank_gold")); }
        }
        return rows;
    }

    @SuppressWarnings("unchecked")
    private Map<String,Object> character(int id) throws Exception {
        var row=store.dashboardCharacter(id);
        if(row==null) return Map.of("character",Map.of());
        var live=dispatcher.dashboardLiveCharacter(id);
        Map<String,Object> root=row.get("inventory") instanceof JsonObject json?JSON.fromJson(json,Map.class):Map.of();
        Map<String,Object> liveInventory=live!=null && live.get("inventory") instanceof Map<?,?> m?(Map<String,Object>)m:null;
        if(liveInventory!=null) root=liveInventory;
        row.put("online",live!=null);
        if(live!=null) {
            row.put("region",live.get("region"));
            row.put("position",Map.of("x",live.get("x"),"z",live.get("z"),"height",live.get("height")));
            row.put("hp",live.get("hp")); row.put("max_hp",live.get("max_hp"));
            row.put("equipment",equipment(root.get("slots"))); row.put("stats",live.get("stats"));
        }
        row.put("gold",root.getOrDefault("gold",0)); row.put("bank_gold",root.getOrDefault("bank_gold",0));
        row.put("slots",root.getOrDefault("slots",Map.of())); row.put("vault",root.getOrDefault("vault",Map.of()));
        row.put("quests",store.quests(id));
        if(!row.containsKey("equipment")) row.put("equipment",equipment(root.get("slots")));
        if(!row.containsKey("stats")) row.put("stats",characterStats(root.get("slots")));
        return Map.of("character",row);
    }

    private Map<String,Integer> characterStats(Object slots) {
        var stats=new TreeMap<String,Integer>();
        stats.put("attack_power",10); stats.put("skill_power",10); stats.put("defense",10);
        stats.put("max_hp",500); stats.put("base_regen",1);
        if(!(slots instanceof Map<?,?> map)) return stats;
        for(var entry:map.entrySet()) {
            if(String.valueOf(entry.getKey()).matches("[0-9]+") || !(entry.getValue() instanceof Map<?,?> item)) continue;
            String key=String.valueOf(item.get("key")); int tier=item.get("tier") instanceof Number n?n.intValue():1;
            try {
                JsonObject mods=InventoryService.GEAR.getAsJsonObject(key).getAsJsonObject("tiers")
                        .getAsJsonObject(Integer.toString(tier)).getAsJsonObject("stats");
                for(var mod:mods.entrySet()) stats.merge(mod.getKey(),mod.getValue().getAsInt(),Integer::sum);
            } catch(Exception ignored) { }
        }
        return stats;
    }

    @SuppressWarnings("unchecked")
    private List<Map<String,Object>> equipment(Object slots) {
        if(!(slots instanceof Map<?,?> map)) return List.of();
        var result=new ArrayList<Map<String,Object>>();
        for(var entry:map.entrySet()) {
            String slot=String.valueOf(entry.getKey());
            if(slot.matches("[0-9]+") || !(entry.getValue() instanceof Map<?,?> item)) continue;
            var row=new LinkedHashMap<String,Object>(); row.put("slot",slot); row.put("key",item.get("key"));
            row.put("tier",item.get("tier")); row.put("count",item.get("count"));
            String key=String.valueOf(item.get("key")); int tier=item.get("tier") instanceof Number n?n.intValue():1;
            try {
                JsonObject gear=InventoryService.GEAR.getAsJsonObject(key);
                JsonObject grade=gear.getAsJsonObject("tiers").getAsJsonObject(Integer.toString(tier));
                row.put("name",grade.get("name").getAsString());
            } catch(Exception ignored) { row.put("name",key); }
            result.add(row);
        }
        return result;
    }

    private List<Map<String,Object>> itemCatalog() throws IOException {
        JsonObject gear=JsonParser.parseString(Files.readString(Path.of("../data/equipment.json"))).getAsJsonObject();
        JsonObject goods=JsonParser.parseString(Files.readString(Path.of("inventory.json"))).getAsJsonObject();
        var rows=new ArrayList<Map<String,Object>>();
        for(var ent:gear.entrySet()) {
            JsonObject item=ent.getValue().getAsJsonObject();
            for(var tier:item.getAsJsonObject("tiers").entrySet()) {
                JsonObject t=tier.getValue().getAsJsonObject();
                rows.add(Map.of("key",ent.getKey(),"slot",item.get("slot").getAsString(),"tier",Integer.parseInt(tier.getKey()),
                        "id",t.get("id").getAsInt(),"name",t.get("name").getAsString(),"stats",t.getAsJsonObject("stats"),"editable",true));
            }
        }
        for(var ent:goods.getAsJsonObject("materials").entrySet()) rows.add(Map.of("key",ent.getKey(),"slot","material","tier",1,
                "id",ent.getValue().getAsInt(),"name",label(ent.getKey()),"stats",new JsonObject(),"editable",false));
        for(String special:List.of("cape","gloves")) for(int tier=1;tier<=6;tier++) rows.add(Map.of("key",special,"slot",special.equals("cape")?"back":"gloves","tier",tier,
                "id",special.equals("cape")?-200-tier:-210-tier,"name",label(special)+" T"+tier,"stats",new JsonObject(),"editable",false));
        return rows;
    }

    private void createAccount(HttpExchange e) throws Exception {
        method(e,"POST"); JsonObject b=body(e); long id=store.createAdminAccount(str(b,"username"),str(b,"password"),str(b,"characterName"));
        if(id<=0) throw new IllegalArgumentException("Account could not be created. Check its name, password and whether the name is already in use.");
        send(e,200,Map.of("ok",true,"message","Test account #"+id+" created."));
    }

    private void giveItem(HttpExchange e) throws Exception {
        method(e,"POST"); JsonObject b=body(e);
        String result=dispatcher.adminGiveItem(integer(b,"characterId"),str(b,"key"),integer(b,"tier"),integer(b,"count"));
        if(!result.equals("Item granted.")) throw new IllegalArgumentException(result);
        send(e,200,Map.of("ok",true,"message",result));
    }

    private void giveGold(HttpExchange e) throws Exception {
        method(e,"POST"); JsonObject b=body(e);
        String result=dispatcher.adminAdjustGold(integer(b,"characterId"),longValue(b,"amount"));
        if(!result.equals("Gold updated.")) throw new IllegalArgumentException(result);
        send(e,200,Map.of("ok",true,"message",result));
    }

    private void editItem(HttpExchange e) throws Exception {
        method(e,"POST"); JsonObject b=body(e);
        if(!b.has("stats") || !b.get("stats").isJsonObject()) throw new IllegalArgumentException("Stats are required.");
        String result=dispatcher.adminEditGear(str(b,"key"),integer(b,"tier"),str(b,"name"),b.getAsJsonObject("stats"));
        if(!result.startsWith("Saved item definition")) throw new IllegalArgumentException(result);
        send(e,200,Map.of("ok",true,"message",result));
    }

    private static Map<String,String> query(HttpExchange e) {
        var values=new HashMap<String,String>(); String raw=e.getRequestURI().getRawQuery(); if(raw==null)return values;
        for(String pair:raw.split("&")) { String[] s=pair.split("=",2); try { values.put(URLDecoder.decode(s[0],StandardCharsets.UTF_8),URLDecoder.decode(s.length>1?s[1]:"",StandardCharsets.UTF_8)); } catch(IllegalArgumentException ignored){} }
        return values;
    }
    private static JsonObject body(HttpExchange e) throws IOException {
        return body(e,BODY_LIMIT);
    }
    private static JsonObject body(HttpExchange e,int limit) throws IOException {
        byte[] bytes=e.getRequestBody().readNBytes(limit+1);
        if(bytes.length>limit) throw new IllegalArgumentException("Request is too large.");
        try { return JsonParser.parseString(new String(bytes,StandardCharsets.UTF_8)).getAsJsonObject(); }
        catch(RuntimeException error) { throw new IllegalArgumentException("Invalid JSON request."); }
    }
    private static java.math.BigDecimal number(JsonObject b,String key) {
        var value=b.get(key);
        if(value==null || !value.isJsonPrimitive() || !value.getAsJsonPrimitive().isNumber())
            throw new IllegalArgumentException("Expected a number for "+key);
        return value.getAsBigDecimal();
    }
    private static int priceNumber(JsonObject b,String key) {
        try { return number(b,key).intValueExact(); }
        catch(ArithmeticException ex) { throw new IllegalArgumentException("Expected a whole number within range for "+key); }
    }

    private static String str(JsonObject b,String k) { return b.has(k)&&!b.get(k).isJsonNull()?b.get(k).getAsString():""; }
    private static int integer(JsonObject b,String k) { return b.has(k)?b.get(k).getAsInt():-1; }
    private static int integer(String value,int fallback) { try{return Integer.parseInt(value);}catch(Exception e){return fallback;} }
    private static long longValue(JsonObject b,String k) { return b.has(k)?b.get(k).getAsLong():0; }
    private static String label(String s) { return s.replace('_',' '); }
    private static String safe(String s) { return s==null?"request failed":s.substring(0,Math.min(s.length(),300)); }
    private static void requireJson(HttpExchange e) {
        if(!"application/json".equalsIgnoreCase(e.getRequestHeaders().getFirst("Content-Type")))
            throw new IllegalArgumentException("Expected JSON.");
    }
    private static void method(HttpExchange e,String expected) throws MethodError { if(!expected.equals(e.getRequestMethod()))throw new MethodError("method not allowed"); }
    private static void sendFile(HttpExchange e, Path file, String type) throws IOException {
        byte[] bytes=Files.readAllBytes(file);
        e.getResponseHeaders().set("Content-Type",type);
        e.getResponseHeaders().set("Cache-Control","no-store");
        e.getResponseHeaders().set("X-Content-Type-Options","nosniff");
        e.sendResponseHeaders(200,bytes.length);
        try(var out=e.getResponseBody()){out.write(bytes);}
    }
    private static void send(HttpExchange e,int status,Object payload) throws IOException {
        byte[] bytes=JSON.toJson(payload).getBytes(StandardCharsets.UTF_8);
        e.getResponseHeaders().set("Content-Type","application/json; charset=utf-8");
        e.getResponseHeaders().set("Cache-Control","no-store"); e.getResponseHeaders().set("X-Content-Type-Options","nosniff");
        e.sendResponseHeaders(status,bytes.length); try(var out=e.getResponseBody()){out.write(bytes);}
    }
    private static final class MethodError extends Exception { MethodError(String message){super(message);} }
}
