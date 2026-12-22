package com.example.mmo.application;

import com.example.mmo.game.World;
import com.example.mmo.game.navigation.NavigationMap.Point;
import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.persistence.BlackMarket;
import com.example.mmo.server.event.ServerEvent;
import com.example.mmo.server.event.game.QuestProgressEvent;
import com.google.gson.*;

import java.nio.file.*;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.sql.SQLException;
import java.util.*;

/** One instance per authenticated character. Only the game loop calls this service. */
public final class InventoryService {
    static final Gson JSON = new Gson();
    static final Set<String> ONE_HAND = Set.of("arming_sword", "katana", "longsword", "scimitar", "flail", "mace", "waraxe", "trident", "scythe", "long_spear", "curse_staff", "loop_staff", "s_staff", "great_bow", "recurve_bow");
    static final int BAG = 35, BANK = 45;
    private static final JsonObject GOODS = read("inventory.json");
    public static final JsonObject GEAR = read("../data/equipment.json");

    static {
        GOODS.add("RECIPES",read("../data/crafting.json"));
    }

    private static int ingredientTier(String key,int tier) {
        return switch(key) {
            case "prism_shard" -> 4;
            case "azure_scale" -> 5;
            case "solar_thread" -> 6;
            default -> tier;
        };
    }

    static JsonObject read(String path) {
        try { return JsonParser.parseString(Files.readString(Path.of(path))).getAsJsonObject(); }
        catch (IOException e) { throw new IllegalStateException("Missing server catalog " + path, e); }
    }

    public static synchronized void editGearTier(String key,int tier,String name,JsonObject stats) throws IOException {
        if (key==null || !GEAR.has(key) || tier<1 || tier>6 || name==null || name.isBlank() || name.length()>100)
            throw new IllegalArgumentException("Choose a valid item, tier and name.");
        var current=GEAR.getAsJsonObject(key).getAsJsonObject("tiers").getAsJsonObject(Integer.toString(tier));
        if (current==null) throw new IllegalArgumentException("That item tier does not exist.");
        var allowed=current.getAsJsonObject("stats");
        var nextStats=new JsonObject();
        if(allowed.has("resource_type")) nextStats.add("resource_type",allowed.get("resource_type"));
        for(var entry:stats.entrySet()) {
            if(entry.getKey().equals("resource_type") && allowed.has("resource_type")) continue;
            if (!allowed.has(entry.getKey()) || !entry.getValue().isJsonPrimitive()
                    || !entry.getValue().getAsJsonPrimitive().isNumber())
                throw new IllegalArgumentException("Unknown item stat: "+entry.getKey());
            double numeric=entry.getValue().getAsDouble();
            if (!Double.isFinite(numeric) || numeric!=Math.rint(numeric))
                throw new IllegalArgumentException("Item stats must be whole numbers.");
            int value=(int)numeric;
            if (value < -1000 || value > 10000) throw new IllegalArgumentException("Item stat is outside the supported range.");
            nextStats.addProperty(entry.getKey(),value);
        }
        if(allowed.has("resource_type") && (!nextStats.has("gather_speed_ms") || !nextStats.has("gather_power")
                || nextStats.get("gather_speed_ms").getAsInt()<400 || nextStats.get("gather_speed_ms").getAsInt()>5000
                || nextStats.get("gather_power").getAsInt()<1 || nextStats.get("gather_power").getAsInt()>96))
            throw new IllegalArgumentException("Tool swing must be 400–5000 ms and power 1–96.");
        var disk=JsonParser.parseString(Files.readString(Path.of("../data/equipment.json"))).getAsJsonObject();
        var diskTier=disk.getAsJsonObject(key).getAsJsonObject("tiers").getAsJsonObject(Integer.toString(tier));
        diskTier.addProperty("name",name.strip());
        diskTier.add("stats",nextStats);
        Path target=Path.of("../data/equipment.json").toAbsolutePath();
        Path temp=target.resolveSibling("equipment.json.tmp");
        Files.writeString(temp,new GsonBuilder().setPrettyPrinting().create().toJson(disk)+System.lineSeparator(),StandardCharsets.UTF_8);
        try { Files.move(temp,target,StandardCopyOption.REPLACE_EXISTING,StandardCopyOption.ATOMIC_MOVE); }
        catch (AtomicMoveNotSupportedException unsupported) { Files.move(temp,target,StandardCopyOption.REPLACE_EXISTING); }
        current.addProperty("name",name.strip());
        current.add("stats",nextStats.deepCopy());
    }

    record Item(long uid, String key, int tier, int count, int definition, String instanceId, String craftedBy) {
        Item(long uid,String key,int tier,int count,int definition) {
            this(uid,key,tier,count,definition,null,null);
        }
        Item quantity(int n) { return new Item(uid,key,tier,n,definition,instanceId,craftedBy); }
    }
    record Drop(Item item, String region, Point point, Point anchor, long expires, int gold) {}
    static final class Bag {
        long rev, serial, gold, bank_gold, milledAt;
        int[] millYield, metalYield, essenceYield;
        Map<String,Item> slots = new LinkedHashMap<>(), vault = new LinkedHashMap<>();
        Map<Long,Drop> drops = new LinkedHashMap<>();


        Item mint(String key, int tier, int count) {
            require(count > 0 && count <= limit(key), "Invalid quantity.");
            return new Item(++serial, key, tier, count, definition(key,tier));
        }
    }

    static final class Command {
        transient BlackMarket.Sale sale;
        String action, src = "", dest = "", key = "", bank, shop, offer;
        Long rev;
        long uid, drop_id, amount;
        int from = -1, to = -1, station, npc, count, price, tier, id;
        Boolean deposit, sell;
    }

    private final int id;
    private final World world;
    private final PlayerStore store;
    private final java.util.function.Consumer<ServerEvent> eventSink;
    private Bag state;
    private final QuestService quests;
    private Auction.Settlement settlement;
    private String auditReason = "inventory_updated";

    Auction.Settlement takeSettlement() {
        var result = settlement;
        settlement = null;
        return result;
    }
    void install(Bag committed) { state = committed; }

    public InventoryService(int id, World world, PlayerStore store) throws SQLException {
        this(id, world, store, QuestCatalog.shared(), null);
    }

    public InventoryService(int id, World world, PlayerStore store, QuestCatalog catalog,
                            java.util.function.Consumer<ServerEvent> eventSink) throws SQLException {
        this.id = id;
        this.world = world;
        this.store = store;
        this.eventSink = eventSink;
        reload();
        this.quests = new QuestService(this, store, catalog);
    }

    public QuestService quests() { return quests; }
    QuestCatalog catalog() { return quests.catalog(); }
    int characterId() { return id; }
    public String region() { return world.snapshot(id).region(); }
    static Set<String> questItemKeys() {
        var keys = new TreeSet<String>();
        keys.addAll(GEAR.keySet());
        keys.addAll(GOODS.getAsJsonObject("materials").keySet());
        keys.add("gloves"); keys.add("cape");
        return keys;
    }

    private static Bag starter() {
        var seed = new Bag();
        seed.slots.put("main_hand", seed.mint("arming_sword", 1, 1));
        for (var entry : GOODS.getAsJsonArray("starter")) {
            var row = entry.getAsJsonArray();
            seed.slots.put(free(seed.slots, BAG), seed.mint(row.get(0).getAsString(),
                    row.get(1).getAsInt(), row.size() == 3 ? row.get(2).getAsInt() : 1));
        }

        return seed;
    }

    private void reload() throws SQLException {
        state = JSON.fromJson(store.inventory(id, JSON.toJson(starter())), Bag.class);
    }

    // Previewing a new character must not create an inventory or enter the world.
    static Map<String,Item> preview(String snapshot) {
        return equipment(snapshot == null ? starter() : JSON.fromJson(snapshot, Bag.class));
    }

    public String snapshot(String message) {
        if (atMarket()) {
            var slots=new HashMap<String,BlackMarket.Type>();
            state.slots.forEach((src,item)-> {
                if(numbered(src,BAG) && item.instanceId!=null) slots.put(src,marketType(item));
            });
            var bag=JSON.toJsonTree(state).getAsJsonObject();
            try {
                bag.add("marketQuotes",JSON.toJsonTree(slots.isEmpty()?Map.of():store.market.quotes(slots)));
            } catch(SQLException e) {
                message="Market prices unavailable.";
                e.printStackTrace();
            }
            return JSON.toJson(Map.of("state",bag,"message",message));
        }
        return JSON.toJson(Map.of("state",state, "message",message));
    }

    private boolean atMarket() {
        return world.nearService(id,101) && world.snapshot(id).region().equals("ruins2");
    }

    public static List<BlackMarket.Type> marketTypes() {
        var types=new LinkedHashSet<BlackMarket.Type>();
        for(var value:GOODS.getAsJsonObject("RECIPES").entrySet()) {
            var recipe=value.getValue().getAsJsonObject();
            types.add(marketType(recipe.get("key").getAsString(),recipe.get("tier").getAsInt()));
        }
        return List.copyOf(types);
    }

    private static BlackMarket.Type marketType(Item item) {
        return marketType(item.key,item.tier);
    }

    public static BlackMarket.Type marketType(String key,int tier) {
        String group=switch(slotForKey(key)) {
            case "main_hand" -> "weapon";
            case "ring","neck","back" -> "accessory";
            default -> "armor";
        };
        return new BlackMarket.Type(key,tier,group);
    }

    String receipt(Auction.Receipt receipt) {
        return JSON.toJson(Map.of("state",state, "message","", "receipt",receipt));
    }

    public Map<String,Item> equipment() {
        return equipment(state);
    }

    private static Map<String,Item> equipment(Bag state) {
        var gear = new TreeMap<String,Item>();
        state.slots.forEach((slot,item) -> { if (!numbered(slot, BAG)) gear.put(slot,item); });
        return gear;
    }

    private static final Set<String> BOSSES=Set.of("veyl","kharoz","vorrakh","ossivar","prismarch",
            "azure_dragon","eclipse_seraph","rimefang","vesperion","black_dragon");

    void defeat(String species,Point point,Point anchor) throws SQLException {
        var next=copy();
        auditReason = "monster_loot";
        var items=new ArrayList<Item>();
        var random=java.util.concurrent.ThreadLocalRandom.current();
        int gold=5;
        switch(species) {
            case "veyl" -> gold=235;
            case "kharoz", "vorrakh" -> { gold=155; items.add(next.mint("solar_thread",6,1)); }
            case "ossivar" -> gold=160;
            case "prismarch" -> { gold=45; items.add(next.mint("prism_shard",4,1)); }
            case "azure_dragon" -> { gold=70; items.add(next.mint("azure_scale",5,1)); }
            case "eclipse_seraph" -> { gold=120; items.add(next.mint("solar_thread",6,1)); }
            case "forest_wolf" -> {
                if(random.nextDouble()<.7) items.add(next.mint("straight_guard",1,random.nextInt(1,3)));
                if(random.nextDouble()<.02) items.add(next.mint("longblade_spine",1,1));
            }
            case "goblin" -> { if(random.nextDouble()<.6) items.add(next.mint("razor_fang",1,random.nextInt(1,4))); }
        }
        if(BOSSES.contains(species)) {
            var prize=store.market.draw();
            if(prize!=null) {
                auditReason="boss_loot";
                items.add(new Item(++next.serial,prize.key(),prize.tier(),1,definition(prize.key(),prize.tier()),
                        prize.uuid(),prize.maker()));
            }
        }
        items.add(next.mint("knowledge_essence",1,1));
        for(var item:items) {
            next.drops.put(++next.serial,new Drop(item,world.snapshot(id).region(),point,anchor,System.currentTimeMillis()+90000,gold));
            gold=0;
        }
        commit(next);
        emit(new QuestProgressEvent(quests, QuestService.Cause.KILL, species, null));
    }

    private void emit(ServerEvent event) {
        if (eventSink != null) eventSink.accept(event);
    }

    int countItem(String key, Integer tier) {
        int count = 0;
        for (var entry : state.slots.entrySet()) {
            var item = entry.getValue();
            if (numbered(entry.getKey(), BAG) && key.equals(item.key) && (tier == null || tier == item.tier)) count += item.count;
        }
        return count;
    }

    Bag copyState() { return copy(); }
    long revision() { return state.rev; }
    void finishQuest(Bag next, String questId, String progress, int version, long now) throws SQLException {
        next.rev++;
        String encoded = JSON.toJson(next);
        require(encoded.length() <= 60000, "Wait for drops to expire.");
        if (!store.completeQuest(id, state.rev, encoded, questId, progress, version, now)) {
            reload();
            throw new IllegalArgumentException("Bag or quest changed. Try again.");
        }
        state = next;
    }

    public List<Long> nearby() {
        var ids = new ArrayList<Long>();
        long now = System.currentTimeMillis();
        state.drops.forEach((key,drop) -> {
            if (drop.expires > now && world.canCollect(id, drop.region, drop.point, drop.anchor)) ids.add(key);
        });
        return ids;
    }

    public boolean expired() {
        long now = System.currentTimeMillis();
        return state.drops.values().stream().anyMatch(drop -> drop.expires <= now);
    }

    public String request(String payload) { return request(payload,0); }

    String request(String payload,int combat) {
        settlement = null;
        try {
            require(payload.length() <= 2048, "Invalid request.");
            var cmd = JSON.fromJson(payload, Command.class);
            require(cmd != null && cmd.action != null && cmd.src != null && cmd.dest != null && cmd.key != null,
                    "Invalid request.");
            require(cmd.rev != null && cmd.rev == state.rev, "Bag changed. Try again.");
            if(combat==2) require(Set.of("move","split","pickup","pickup_nearby","drop").contains(cmd.action),
                    "Finish active combat before using equipment or services.");
            auditReason = cmd.action;
            if (cmd.action.equals("market_quotes")) {
                require(atMarket(),"Visit the Black Market.");
                return "";
            }
            if (cmd.action.startsWith("auction_")) {
                require(world.nearService(id,104), "Move closer to the auctioneer.");
                settlement = store.auction.transaction(tx -> new Auction(tx,id).execute(cmd));
                install(settlement.bags().get(id));
                quests.touchInventory();
                return "";
            }
            var next = copy();
            apply(next, cmd);
            require(combat==0 || equipment(next).equals(equipment(state)),"Cannot change gear in combat.");
            commit(next,cmd.sale);
            if (cmd.action.equals("craft") || cmd.action.equals("refine")) {
                var offers = GOODS.getAsJsonObject(cmd.action.equals("craft") ? "RECIPES" : "REFINE");
                if (cmd.offer != null && offers.has(cmd.offer)) {
                    var product = offers.getAsJsonObject(cmd.offer);
                    emit(new QuestProgressEvent(quests, QuestService.Cause.CRAFT,
                            product.get("key").getAsString(), product.get("tier").getAsInt()));
                }
            }
            return "";
        } catch (IllegalArgumentException | JsonParseException e) {
            return e instanceof JsonParseException ? "Invalid request." : e.getMessage();
        } catch (SQLException e) {
            e.printStackTrace();
            return "Inventory save failed.";
        }
    }

    public void expire() throws SQLException {
        if (expired()) { auditReason = "expire_drops"; commit(copy()); }
    }

    public String adminGiveItem(String key,int tier,int count) {
        try {
            var next=copy();
            require(count>0 && count<=99,"Quantity must be between 1 and 99.");
            store(next.slots,next.mint(key,tier,count),BAG);
            auditReason="admin_give_item";
            commit(next);
            return "";
        } catch (IllegalArgumentException | SQLException error) { return error.getMessage(); }
    }

    public String adminAdjustGold(long amount) {
        try {
            require(amount!=0 && amount>=-1_000_000_000L && amount<=1_000_000_000L,
                    "Gold adjustment must be between 1 and 1,000,000,000.");
            var next=copy();
            require(next.gold+amount>=0 && (amount<=0 || next.gold<=Long.MAX_VALUE-amount),
                    "Gold balance is outside the supported range.");
            next.gold+=amount;
            auditReason="admin_adjust_gold";
            commit(next);
            return "";
        } catch (IllegalArgumentException | SQLException error) { return error.getMessage(); }
    }

    void gather(String key,int amount,Point point) throws SQLException {
        var next=copy();
        var item=next.mint(key,1,amount);
        next.drops.put(++next.serial,new Drop(item,world.snapshot(id).region(),point,point,System.currentTimeMillis()+90000,0));
        auditReason="gather_"+key;
        commit(next);
        emit(QuestProgressEvent.gathered(quests, key.equals("wood_log") ? "wood" : key, amount));
    }

    // A trade transfers only offered items. Leave drop expiry to its own ledger transaction.
    Bag tradeCopy() { return JSON.fromJson(JSON.toJson(state), Bag.class); }

    private Bag copy() {
        var next = tradeCopy();
        long now = System.currentTimeMillis();
        next.drops.values().removeIf(d -> d.expires <= now);
        return next;
    }

    private void commit(Bag next) throws SQLException { commit(next,null); }

    private void commit(Bag next,BlackMarket.Sale sale) throws SQLException {
        next.rev++;
        String encoded = JSON.toJson(next);
        require(encoded.length() <= 60000, "Wait for drops to expire or cancel an order.");
        if (!store.saveInventory(id, state.rev, encoded,auditReason,sale)) {
            reload();
            throw new IllegalArgumentException("Bag changed. Try again.");
        }
        state = next;
        quests.touchInventory();
    }

    static void require(boolean valid, String reason) {
        if (!valid) throw new IllegalArgumentException(reason);
    }

    static int limit(String key) { return GOODS.getAsJsonObject("materials").has(key) ? 99 : 1; }

    static int definition(String key, int tier) {
        require(tier >= 1 && tier <= 6, "Invalid tier.");
        if (limit(key) > 1) return GOODS.getAsJsonObject("materials").get(key).getAsInt();
        if (key.equals("cape")) return -200-tier;
        if (key.equals("gloves")) return -210-tier;
        require(GEAR.has(key) && GEAR.getAsJsonObject(key).getAsJsonObject("tiers").has(""+tier), "Unknown item.");
        return GEAR.getAsJsonObject(key).getAsJsonObject("tiers").getAsJsonObject(""+tier).get("id").getAsInt();
    }

    private static String slot(Item item) {
        return slotForKey(item.key);
    }

    private static String slotForKey(String key) {
        return switch (key) {
            case "cape" -> "back";
            case "gloves" -> "gloves";
            default -> limit(key) > 1 ? "" : GEAR.getAsJsonObject(key).get("slot").getAsString();
        };
    }

    static boolean numbered(String s, int capacity) {
        return s.matches("0|[1-9][0-9]?") && Integer.parseInt(s) < capacity;
    }

    private static boolean fits(String s, Item item) {
        return numbered(s, BAG) || (!s.isEmpty() && slot(item).equals(s.equals("ring2") ? "ring" : s));
    }

    static Item owned(Map<String,Item> slots, Command c) {
        Item item = slots.get(c.src);
        require(item != null && item.uid == c.uid, "That item moved.");
        return item;
    }

    private static String free(Map<String,Item> slots, int capacity) {
        for (int i=0; i<capacity; i++) if (!slots.containsKey(""+i)) return ""+i;
        throw new IllegalArgumentException(capacity == BAG ? "Make room in your bag." : "The bank is full.");
    }

    private static boolean merge(Item a, Item b) {
        return b != null && a.key.equals(b.key) && a.tier == b.tier && limit(a.key) > 1;
    }

    static void store(Map<String,Item> slots, Item item, int capacity) {
        for (var entry : slots.entrySet()) {
            var other = entry.getValue();
            if (!merge(item,other)) continue;
            int n = Math.min(item.count, limit(item.key)-other.count);
            entry.setValue(other.quantity(other.count+n));
            if (n == item.count) return;
            item = item.quantity(item.count-n);
        }
        slots.put(free(slots,capacity), item);
    }

    static void take(Map<String,Item> slots, String src, int count) {
        Item item = slots.get(src);
        require(count > 0 && count <= item.count, "Invalid quantity.");
        if (item.count == count) slots.remove(src);
        else slots.put(src, item.quantity(item.count-count));
    }

    static void consume(Bag d, String key, int tier, int count) {
        consume(d, key, tier, count, false);
    }

    /** Tier 0 means any tier. */
    static Item consume(Bag d, String key, int tier, int count, boolean anyTier) {
        for (String src : List.copyOf(d.slots.keySet())) {
            var item = d.slots.get(src);
            if (!numbered(src,BAG) || !key.equals(item.key) || (!anyTier && tier != item.tier)) continue;
            int n = Math.min(item.count, count);
            take(d.slots,src,n);
            count -= n;
            if (count == 0) return item;
        }
        throw new IllegalArgumentException("Missing required items.");
    }

    private static void transfer(Map<String,Item> source, String src, Map<String,Item> target, String dest) {
        require(source != target || !src.equals(dest), "Choose another slot.");
        Item a = source.get(src), b = target.get(dest);
        if (merge(a,b)) {
            int n = Math.min(a.count, limit(b.key)-b.count);
            require(n > 0, "Stack already full.");
            take(source,src,n);
            target.put(dest,b.quantity(b.count+n));
        } else {
            if (b == null) source.remove(src);
            else source.put(src,b);
            target.put(dest,a);
        }
    }

    private void apply(Bag d, Command c) throws SQLException {
        var slots = d.slots;
        switch (c.action) {
            case "pickup", "pickup_nearby" -> {
                var inReach = nearby();
                require(!inReach.isEmpty() && (!c.action.equals("pickup") || inReach.contains(c.drop_id)),
                        "Drop unavailable or out of reach.");
                for (long key : inReach) {
                    if (c.action.equals("pickup") && key != c.drop_id) continue;
                    var drop=d.drops.remove(key);
                    if(drop.item!=null) store(slots,drop.item,BAG);
                    d.gold+=drop.gold;
                }
            }
            case "bank_item", "bank_gold" -> bank(d,c);
            case "mill_wood", "smelt_ore", "refine_essence" -> refine(d,c.action,c.station,System.currentTimeMillis(),java.util.concurrent.ThreadLocalRandom.current());
            case "buy", "sell", "craft", "refine" -> trade(d,c);
            case "drop" -> {
                var item = owned(slots,c);
                require(!item.key.equals("venom_extractor"), "Jernej needs this extractor.");
                require(numbered(c.src,BAG), "Unequip that item first.");
                var player = world.snapshot(id);
                slots.remove(c.src);
                d.drops.put(++d.serial,new Drop(item,player.region(),player.position(),world.anchor(id),
                        System.currentTimeMillis()+90000,0));
            }
            case "split" -> {
                var item = owned(slots,c);
                require(numbered(c.src,BAG) && c.amount > 0 && c.amount < item.count,"Invalid split.");
                take(slots,c.src,(int)c.amount);
                slots.put(free(slots,BAG),d.mint(item.key,item.tier,(int)c.amount));
            }
            case "move", "equip", "unequip" -> move(slots,c);
            default -> throw new IllegalArgumentException("Unknown inventory operation.");
        }
    }

    private static void move(Map<String,Item> slots, Command c) {
        Item item = owned(slots,c);
        String dest = c.dest;
        boolean bag = numbered(c.src,BAG);
        switch (c.action) {
            case "move" -> require(bag && numbered(dest,BAG),"Choose a bag slot.");
            case "equip" -> {
                if (dest.isEmpty()) {
                    dest = slot(item);
                    if (dest.equals("ring") && slots.containsKey("ring") && !slots.containsKey("ring2"))
                        dest = "ring2";
                }
                require(!numbered(dest,BAG), "Choose an equipment slot.");
            }
            case "unequip" -> {
                if (dest.isEmpty()) dest = free(slots,BAG);
                require(!bag && numbered(dest,BAG), "Choose a bag slot.");
            }
        }
        require(fits(dest,item) && (!slots.containsKey(dest) || fits(c.src,slots.get(dest))),
                "Choose a compatible slot.");
        transfer(slots,c.src,slots,dest);
        require(slots.containsKey("main_hand"), "Swap in another main hand first.");
        if (slots.containsKey("off_hand") && !ONE_HAND.contains(slots.get("main_hand").key)) {
            require(c.src.equals("main_hand") || dest.equals("main_hand"), "Equip a one-handed weapon first.");
            slots.put(free(slots,BAG), slots.remove("off_hand"));
        }
    }

    private void bank(Bag d, Command c) {
        require("BANK_CITY_1".equals(c.bank) && world.nearService(id,103), "Move closer to the banker.");
        if (c.action.equals("bank_gold")) {
            require(c.deposit != null && c.amount > 0 && c.amount <= (c.deposit ? d.gold : d.bank_gold),
                    "Invalid gold amount.");
            long delta = c.deposit ? c.amount : -c.amount;
            d.gold -= delta;
            d.bank_gold += delta;
            return;
        }
        require((c.from == 0 || c.from == 1) && (c.to == 0 || c.to == 1)
                && numbered(c.src,c.from == 0 ? BAG : BANK),"Invalid bank transfer.");
        var source = c.from == 0 ? d.slots : d.vault;
        var target = c.to == 0 ? d.slots : d.vault;
        int cap = c.to == 0 ? BAG : BANK;
        var item = owned(source,c);
        if (c.dest.isEmpty() && source != target) {
            source.remove(c.src);
            store(target,item,cap);
        } else {
            require(numbered(c.dest,cap),"Invalid destination.");
            transfer(source,c.src,target,c.dest);
        }
    }

    void refine(Bag d, String action, int station, long now, Random random) {
        var recipe=GOODS.getAsJsonObject(switch(action) {
            case "mill_wood" -> "SAWMILL";
            case "smelt_ore" -> "FURNACE";
            case "refine_essence" -> "ESSENCE";
            default -> throw new IllegalArgumentException(action);
        });
        var rules=GOODS.getAsJsonObject("REFINING");
        var levels=rules.getAsJsonArray("chances");
        int index=station-recipe.get("first").getAsInt();
        require(index>=0 && index<levels.size() && world.nearService(id,station),"Move closer to the station.");
        require(now-d.milledAt>=rules.get("duration_ms").getAsLong(),"Refining is still in progress.");
        int price=recipe.get("gold").getAsInt();
        require(d.gold>=price,"Not enough gold.");
        consume(d,recipe.get("input").getAsString(),1,1);
        d.gold-=price;
        var chances=levels.get(index).getAsJsonArray();
        int[] results=new int[chances.size()];
        switch(action) {
            case "mill_wood" -> d.millYield=results;
            case "smelt_ore" -> d.metalYield=results;
            case "refine_essence" -> d.essenceYield=results;
        }
        d.milledAt=now;
        // Reserve space for every possible result before rolling. A full bag
        // must never let a player discard just the rolls they dislike.
        var space=new LinkedHashMap<>(d.slots);
        for(int i=0;i<chances.size();i++) {
            String key=recipe.getAsJsonArray("outputs").get(i).getAsString();
            int amount=rules.getAsJsonArray("amounts").get(i).getAsInt();
            store(space,new Item(0,key,i+1,amount,definition(key,i+1)),BAG);
        }
        for(int i=0;i<chances.size();i++) {
            if(random.nextDouble()*100>=chances.get(i).getAsDouble()) continue;
            String key=recipe.getAsJsonArray("outputs").get(i).getAsString();
            int amount=rules.getAsJsonArray("amounts").get(i).getAsInt();
            results[i]=amount;
            store(d.slots,d.mint(key,i+1,amount),BAG);
        }
    }

    private void trade(Bag d, Command c) throws SQLException {
        boolean smith = c.station == 107;
        boolean bench = c.action.equals("craft") || c.action.equals("refine");
        int station = bench ? 102 : smith ? 107 : 101;
        require(c.station == station && (!smith || "starter_blacksmith".equals(c.shop))
                && world.nearService(id,station), "Visit the correct station.");
        boolean dealer = station == 101 && atMarket();
        require(!dealer || c.action.equals("sell"),"The Black Market only buys gear.");
        if (c.action.equals("sell")) {
            var item = owned(d.slots,c);
            require(!item.key.equals("venom_extractor"), "Jernej needs this extractor.");
            require(numbered(c.src,BAG),"Choose a bag slot.");
            require(!dealer || !slot(item).isEmpty(),"The Black Market only buys gear.");
            if(dealer && item.instanceId!=null) {
                require(item.count==1 && c.price>0,"Refresh the Black Market offer.");
                auditReason="black_market_sale";
                c.sale=new BlackMarket.Sale(marketType(item),item.instanceId,c.price);
                take(d.slots,c.src,1);
                d.gold+=c.price;
                return;
            }
            auditReason = smith ? "smith_sale" : "trader_sale";
            take(d.slots,c.src,1);
            d.gold += switch (item.key) {
                case "straight_guard" -> 2;
                case "razor_fang" -> 4;
                case "longblade_spine" -> 6;
                default -> 5 * item.tier;
            };
            return;
        }
        var offers = GOODS.getAsJsonObject(switch (c.action) {
            case "craft" -> "RECIPES";
            case "refine" -> "REFINE";
            default -> smith ? "SMITH_STOCK" : "STOCK";
        });
        require(c.offer != null && offers.has(c.offer), "Unknown offer.");
        var offer = offers.getAsJsonObject(c.offer);
        if (bench) {
            offer.getAsJsonObject("cost").entrySet().forEach(e -> consume(d,e.getKey(),
                    ingredientTier(e.getKey(),offer.get("tier").getAsInt()),e.getValue().getAsInt()));
        } else {
            int price = offer.get("price").getAsInt();
            require(d.gold >= price, "Not enough gold.");
            d.gold -= price;
        }
        var product = d.mint(offer.get("key").getAsString(),offer.get("tier").getAsInt(),1);
        if (c.action.equals("craft")) {
            require(limit(product.key)==1,"Crafted gear must be unique.");
            product = new Item(product.uid,product.key,product.tier,1,product.definition,
                    UUID.randomUUID().toString(),store.username(id));
        }
        if (smith && !c.dest.isEmpty()) {
            var old = d.slots.get(c.dest);
            require(numbered(c.dest,BAG) && (old == null || merge(product,old) && old.count < limit(old.key)),
                    "Choose an empty slot or a matching stack.");
            d.slots.put(c.dest,old == null ? product : old.quantity(old.count+1));
        } else store(d.slots,product,BAG);
    }
}
