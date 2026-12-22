package com.example.mmo.application;

import com.example.mmo.game.*;
import com.example.mmo.game.navigation.NavigationMap.Point;
import com.example.mmo.network.*;
import com.example.mmo.protocol.*;
import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.persistence.AuctionRepository.Order;
import com.example.mmo.game.MovementState.Location;
import com.example.mmo.server.event.game.*;
import java.sql.SQLException;
import java.util.concurrent.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.stream.Collectors;
import org.java_websocket.exceptions.WebsocketNotConnectedException;
import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;

/** All session and world mutations, including disconnects, run on the simulation thread. */
public final class MovementDispatcher implements CommandDispatcher, TickListener {
    static final class Session {
        ClientConnection connection;
        byte[] ticket;
        long expires;
        long nextHistory;
        final int id;
        String region;
        boolean transferring;
        final Set<String> channels=new HashSet<>(CHANNELS);
        InventoryService inventory;
        Battle.Hero hero,original;
        Location home;
        String homeRegion,npcPacket;
        Arena.Match match;
        boolean viewing;
        String savedCombat;
        List<Long> nearby = List.of();
        boolean initial = true;
        int look;
        Location saved;
        int ack;
        boolean rejected;
        String questStamp = "";
        long bagRev = -1;

        Session(ClientConnection connection, int id, String region) {
            this.connection = connection;
            this.id = id;
            this.region = region;
        }
    }

    private final Map<UUID, Session> sessions = new LinkedHashMap<>();
    private final Map<String,Battle> battles=new HashMap<>();
    private final Set<String> combatReplies=new HashSet<>();
    private final Map<String,MonsterPopulation> populations;
    private final Social social;
    private final Arena arena;
    private final GameLoop loop;
    private final World world;
    private final PlayerStore store;
    private final QuestCatalog questCatalog;
    private final ExecutorService passwords = Executors.newSingleThreadExecutor();
    private final Set<UUID> pending = new HashSet<>();
    private final Map<UUID,Long> deniedEntry = new HashMap<>();
    private volatile List<Map<String,Object>> dashboardPlayers=List.of();
    private volatile List<Map<String,Object>> dashboardMonsters=List.of();
    private volatile Map<Integer,Map<String,Object>> dashboardLiveCharacters=Map.of();
    private volatile long dashboardTick;

    public MovementDispatcher(GameLoop loop, World world, PlayerStore store) {
        this.loop = loop;
        this.world = world;
        populations = MonsterPopulation.load(world,java.nio.file.Path.of("world-edits"));
        for(String region:Regions.ALL) battles.put(region,new Battle(world,region,populations.get(region)));
        try {
            for(var entry:populations.entrySet()) {
                var directory=java.nio.file.Path.of("world-edits");
                battles.get(entry.getKey()).gathering.enableEditor(directory,entry.getValue());
                world.enableNpcs(entry.getKey(),directory);
            }
        } catch(java.io.IOException e) { throw new java.io.UncheckedIOException(e); }
        try { store.market.startTracking(InventoryService.marketTypes(),InventoryService::marketType); }
        catch(SQLException e) { throw new IllegalStateException("Cannot initialize market history",e); }
        this.store = store;
        this.questCatalog = QuestCatalog.shared();
        this.questCatalog.validateReferences(questReferences());
        battles.get("dragon_lair").raid.attach(store);
        social=new Social(this,store);
        arena=new Arena(this,world,store,sessions.values(),battles);
    }

    private void login(ClientConnection c, int seq, ByteBuffer data, boolean register) {
        String user = PacketDecoder.readString(data);
        String password = PacketDecoder.readString(data);
        // Interactive registration opens the creator. Older clients expect
        // their first hero to be created automatically with the account.
        boolean creator = register && data.remaining()==1 && data.get(data.position())==1;
        if (creator) data.get();
        if (data.hasRemaining() || !pending.add(c.getConnectionId())) {
            c.disconnect();
            return;
        }
        // PBKDF2 must never hold up a simulation tick.
        passwords.execute(() -> {
            long account;
            try { account = store.authenticate(user, password, register, creator); }
            catch (SQLException e) { e.printStackTrace(); account = -1; }
            long id = account;
            loop.enqueueCommand(() -> {
                if (!pending.remove(c.getConnectionId())) return;
                String message = id > 0 ? "Welcome, " + user : id < 0 ? "Login service unavailable."
                        : register ? "Name taken or invalid. Use 3–24 letters, numbers or underscores and a password."
                        : "Invalid username or password.";
                if (id > 0) {
                    c.setAccountId(id);
                    c.setUsername(user);
                    c.setSessionState(SessionState.AUTHENTICATED);
                }
                var response = ByteBuffer.allocate(512);
                response.put((byte)(id > 0 ? 1 : 0));
                PacketEncoder.writeString(response, message);
                response.putLong(loop.getTickCount());
                send(c, seq, MessageType.LOGIN_RESPONSE, response);
                if (id > 0) {
                    try { roster(c, seq, "Choose your character"); }
                    catch (SQLException e) { e.printStackTrace(); c.disconnect(); }
                }
            });
        });
    }

    private void send(ClientConnection c, int seq, MessageType type, ByteBuffer data) {
        c.send(Packet.create(seq, type, Arrays.copyOf(data.array(), data.position())));
    }

    private void terrainClick(Session session, ByteBuffer data, int sequence) {
        var map=world.map(session.region);
        int cell=map.terrainClick(new Point(
                data.getInt(),data.getInt(),data.getInt()));
        long now=loop.getTickCount();
        session.ack=sequence;
        session.rejected=cell<0 || !battles.get(session.region).move(session.hero,map.point(cell).horizontal(),now);
        if(session.rejected && world.snapshot(session.id).owner()==MovementOwner.MANUAL)
            world.stop(session.id,now);
        // Echo only to the requesting player. A later click supersedes this sequence.
        var route=session.rejected ? List.<Point>of()
                : world.remainingRoute(session.id);
        int stride=1+route.size()/5400;
        var reply=ByteBuffer.allocate(1+12*((route.size()+stride-1)/stride));
        reply.put((byte)(session.rejected ? 0 : 1));
        for(int i=0;i<route.size();i+=stride) {
            var p=route.get(Math.min(i+stride,route.size())-1);
            reply.putInt(p.x()).putInt(p.height()).putInt(p.y());
        }
        send(session.connection,sequence,MessageType.ENTITY_MOVE_PLAN,reply);
    }

    private void roster(ClientConnection c, int seq, String message) throws SQLException {
        var heroes = store.roster(c.getAccountId());
        var data = ByteBuffer.allocate(PacketHeader.MAX_LENGTH - PacketHeader.HEADER_SIZE);
        PacketEncoder.writeString(data, message);
        data.put((byte)heroes.size());
        for (var hero : heroes) {
            data.putInt(hero.id());
            PacketEncoder.writeString(data, hero.name());
            data.put((byte)Regions.code(hero.region()));
            var gear = InventoryService.preview(hero.inventory());
            data.put((byte)gear.size());
            gear.forEach((slot, item) -> {
                PacketEncoder.writeString(data, slot);
                PacketEncoder.writeString(data, item.key());
                data.put((byte)item.tier());
            });
        }
        // Keep the original gear records intact. A custom roster has a tail
        // of one appearance per entry in the same order.
        if (heroes.stream().anyMatch(hero -> hero.look()!=0))
            for (var hero : heroes) data.putInt(hero.look());
        send(c, seq, MessageType.CHARACTER_LIST, data);
    }

    private void lobby(ClientConnection c, MessageType type, int seq, ByteBuffer data) throws SQLException {
        if (c.getSessionState() == SessionState.CONNECTED &&
                (type == MessageType.LOGIN_REQUEST || type == MessageType.REGISTER_REQUEST)) {
            login(c, seq, data, type == MessageType.REGISTER_REQUEST);
            return;
        }
        if (c.getSessionState() != SessionState.AUTHENTICATED) {
            c.disconnect();
            return;
        }
        if (type == MessageType.CREATE_CHARACTER) {
            String name = PacketDecoder.readString(data);
            int code = PacketDecoder.readUint8(data);
            String region = code == 1 ? "town" : code == 2 ? "wetlands" : "";
            int look = data.remaining()==4 ? data.getInt() : 0;
            boolean ok = !data.hasRemaining() && store.create(c.getAccountId(), name, region, look);
            roster(c, seq, ok ? "Character created" : "Choose another name. Maximum 8 characters.");
            return;
        }
        if (type != MessageType.ENTER_WORLD_REQUEST || data.remaining() != 4) {
            c.disconnect();
            return;
        }
        int id = data.getInt();
        // An auto-enter client can echo every denial back in the same tick.
        // Cut the loop before issuing more SQLite queries or building a roster.
        long now = loop.getTickCount();
        Long denied = deniedEntry.get(c.getConnectionId());
        if (denied != null && now-denied < GameTiming.SERVER_TPS/4) {
            c.disconnect();
            return;
        }
        if (sessions.size() >= 128) {
            deniedEntry.put(c.getConnectionId(), now);
            roster(c, seq, "Server full. Try again shortly.");
            return;
        }
        var hero = store.list(c.getAccountId()).stream().filter(h -> h.id() == id).findFirst();
        if (hero.isEmpty() || dirty.containsKey(id) || dirtyCombat.containsKey(id) ||
                world.restore(id, hero.get().region(), hero.get().location()) != World.Result.SPAWNED) {
            deniedEntry.put(c.getConnectionId(), now);
            roster(c, seq, "Character unavailable or already online.");
            return;
        }
        var session = new Session(c, id, hero.get().region());
        session.look=hero.get().look();
        try {
            session.inventory = new InventoryService(id, world, store, questCatalog, loop::enqueueEvent);
            session.inventory.expire();
            session.hero=new Battle.Hero(session.id,session.inventory);
            session.savedCombat=store.combat(id);
            session.hero.restore(session.savedCombat,loop.getTickCount());
        } catch (SQLException | RuntimeException error) {
            world.despawn(id);
            error.printStackTrace();
            deniedEntry.put(c.getConnectionId(), now);
            roster(c,seq,"Could not load inventory.");
            return;
        }
        session.hero.name=hero.get().name();
        if(battles.containsKey(session.region)) battles.get(session.region).heroes.put(session.id,session.hero);
        session.ack = seq;
        deniedEntry.remove(c.getConnectionId());
        sessions.put(c.getConnectionId(), session);
        c.setCharacterName(hero.get().name());
        c.setSessionState(SessionState.IN_WORLD);
        zone(session);
    }

    private void zone(Session s) {
        var gate = world.portal(s.region);
        if (gate == null) throw new IllegalStateException("Missing portal for " + s.region);
        var data = ByteBuffer.allocate(37);
        data.put((byte)Regions.code(s.region));
        for (var point : List.of(world.snapshot(s.id).position(),gate,world.approach(s.region)))
            data.putInt(point.x()).putInt(point.height()).putInt(point.y());
        send(s.connection,s.ack,MessageType.ZONE_UPDATE,data);
    }

    private void travel(Session s, ByteBuffer request, int sequence) {
        s.ack = sequence;
        String error = "Stand beside the teleporter and choose a valid route.";
        try {
            if (s.hero.combat(loop.getTickCount())==2) error="Cannot travel in active combat.";
            else if (request.remaining() == 2 && world.teleport(s.id,Regions.name(request.get() & 255),
                    Regions.name(request.get() & 255),(from,to,spawn) -> store.travel(s.id,from,to,spawn))) {
                dirty.remove(s.id);
                s.saved = world.location(s.id);
                leaveBattle(s);
                s.region = world.snapshot(s.id).region();
                s.rejected = false;
                s.initial = true;
                s.transferring = true;
                s.nearby = List.of();
                zone(s);
                return;
            }
        } catch (SQLException failure) {
            failure.printStackTrace();
            error = "Could not save your destination. Try again.";
        }
        var response = ByteBuffer.allocate(256);
        response.put((byte)0);
        PacketEncoder.writeString(response,error);
        send(s.connection,sequence,MessageType.ZONE_UPDATE,response);
    }

    // Keep failed writes for the next checkpoint, even after a socket closes.
    private final Map<Integer, Location> dirty = new HashMap<>();

    private final Map<Integer,String> dirtyCombat=new HashMap<>();
    private void save(Collection<Session> players) {
        for (var session : players) {
            String state=(session.original==null?session.hero:session.original).save(loop.getTickCount());
            if(!state.equals(session.savedCombat)) dirtyCombat.put(session.id,state);
            var location = session.home==null?world.location(session.id):session.home;
            if (!location.equals(session.saved)) dirty.put(session.id, location);
        }
        try {
            store.save(dirty,dirtyCombat);
            for(var session:players) if(dirtyCombat.containsKey(session.id)) session.savedCombat=dirtyCombat.get(session.id);
            dirtyCombat.clear();
            for (var session : players)
                if (dirty.containsKey(session.id)) session.saved = dirty.get(session.id);
            dirty.clear();
        } catch (SQLException e) { e.printStackTrace(); }
    }

    public void shutdown() {
        passwords.shutdownNow();
        save(sessions.values());
    }

    @Override public void dispatch(ClientConnection connection, Packet packet) {
        loop.enqueueCommand(() -> handle(connection, packet));
    }

    void json(Session s, MessageType type, String body) {
        if (s.expires != 0) return;
        try {
            s.connection.send(Packet.create(s.ack, type, body.getBytes(StandardCharsets.UTF_8)));
        } catch (WebsocketNotConnectedException ignored) {
            // Socket teardown is queued on the simulation thread.
        }
    }

    private void inventory(Session s, String message) {
        json(s, MessageType.INVENTORY_UPDATE, s.inventory.snapshot(message));
        s.bagRev = s.inventory.revision();
        ground(s, true);
    }

    private void ground(Session s, boolean force) {
        var ids = s.inventory.nearby();
        if (force || !ids.equals(s.nearby)) {
            s.nearby = ids;
            json(s, MessageType.GROUND_UPDATE, InventoryService.JSON.toJson(ids));
        }
    }

    private record Listing(int id, String key, int tier, int count, int price, boolean sell, boolean mine, String craftedBy) {}

    private void listings(Session viewer, List<Order> orders, boolean reset, boolean traded) {
        // Bound each packet independently of the size of the shared book.
        int offset = 0;
        do {
            int end = Math.min(offset + 128,orders.size());
            var rows = new ArrayList<Listing>();
            for (var o : orders.subList(offset,end)) {
                rows.add(new Listing(o.id(),o.key(),o.tier(),o.count(),o.price(),o.sell(),o.owner()==viewer.id,o.craftedBy()));
            }
            json(viewer,MessageType.AUCTION_LISTINGS,InventoryService.JSON.toJson(
                    Map.of("reset",reset && offset == 0,"last",end==orders.size(),"traded",traded,"rows",rows)));
            offset = end;
        } while (offset < orders.size());
    }

    private void syncMarket(Session viewer) {
        try { listings(viewer,store.auction.openOrders(),true,false); }
        catch (SQLException e) { e.printStackTrace(); viewer.connection.disconnect(); }
    }

    private void publish(Session actor, Auction.Settlement result) {
        // Update live mirrors before handling the next game-loop request.
        for (var peer : sessions.values()) {
            var bag = result.bags().get(peer.id);
            if (bag != null) peer.inventory.install(bag);
        }
        for (var peer : sessions.values()) {
            listings(peer,result.changes(),false,result.receipt().paid()>0);
            if (peer == actor) {
                json(peer,MessageType.INVENTORY_UPDATE,peer.inventory.receipt(result.receipt()));
                ground(peer,true);
            } else if (result.bags().containsKey(peer.id)) {
                inventory(peer,"Your auction order traded.");
            }
        }
    }

    private void appearance(Session viewer, Session subject) {
        json(viewer, MessageType.EQUIPMENT_UPDATE, InventoryService.JSON.toJson(
                Map.of("id",subject.id, "username",subject.connection.getUsername(),
                        "slots",subject.inventory.equipment(),"look",subject.look)));
    }

    boolean activeCombat(Session s) { return s.hero.combat(loop.getTickCount())==2; }

    void leaveBattle(Session s) {
        var battle=battles.get(s.region);
        if(battle==null) return;
        battle.endDuel(s.hero,false);
        battle.cancel(s.hero);
        battle.heroes.remove(s.id);
        s.hero.clearEffects();
        s.hero.max=s.hero.original;
    }

    private static final Set<String> CHANNELS=Set.of("local","world","trade","whisper","party");

    void notice(Session s,String text) {
        json(s,MessageType.CHAT_MESSAGE,InventoryService.JSON.toJson(Map.of("channel","system","text",text)));
    }

    private void chat(Session from,byte[] payload) {
        if (from.expires!=0) return;
        if (payload.length>1200) { notice(from,"Message too long."); return; }
        String line=new String(payload,StandardCharsets.UTF_8).strip();
        String[] parts=line.split(" +",2);
        String channel=parts[0].toLowerCase(Locale.ROOT);
        String text=parts.length==2 ? parts[1] : "";
        if(channel.equals("global")) channel="world";
        if ((channel.equals("join") || channel.equals("leave")) && CHANNELS.contains(text)) {
            if (channel.equals("join")) from.channels.add(text);
            else from.channels.remove(text);
            notice(from,text+(channel.equals("join")?" enabled.":" muted."));
            return;
        }
        if (channel.equals("wisper")) channel="whisper";
        if (!CHANNELS.contains(channel) || !from.channels.contains(channel)) {
            notice(from,"Unknown or muted channel.");
            return;
        }
        if(channel.equals("party") && Social.party(from)==null) { notice(from,"Join a party first."); return; }
        String username=from.connection.getUsername();
        String recipient=null;
        Session recipientSession=null;
        if (channel.equals("whisper")) {
            String[] whisper=text.split(" +",2);
            if (whisper.length!=2 || !PlayerStore.validName(whisper[0].replaceFirst("^@",""))) {
                notice(from,"Use /whisper @username message");
                return;
            }
            String name=whisper[0].replaceFirst("^@","");
            // Bare names identify characters. Explicit @handles identify accounts.
            for (var peer:sessions.values()) {
                String address=whisper[0].startsWith("@") ? peer.connection.getUsername() : peer.hero.name;
                if(peer.expires==0 && !peer.transferring && peer.channels.contains(channel) && name.equalsIgnoreCase(address)) {
                    if(recipientSession!=null) { notice(from,"Ambiguous name. Use @username."); return; }
                    recipientSession=peer;
                    recipient=peer.connection.getUsername();
                }
            }
            if (recipient==null) { notice(from,"Whisper recipient unavailable."); return; }
            text=whisper[1];
        }
        if (text.isBlank() || text.codePointCount(0,text.length())>240 ||
                text.codePoints().anyMatch(c -> Character.isISOControl(c) || Character.getType(c)==Character.FORMAT
                        || c==0x2028 || c==0x2029 || c==0xfffd)) {
            notice(from,"Enter 1–240 characters on one line.");
            return;
        }
        try {
            long remaining=store.recordChat(from.connection.getAccountId(),from.id,username,from.region,
                    channel,recipient,text,System.currentTimeMillis());
            if (remaining>0) {
                notice(from,"Wait "+((remaining+999)/1000)+"s before posting in "+channel+".");
                return;
            }
        } catch (SQLException e) {
            e.printStackTrace();
            notice(from,"Chat unavailable. Message not sent.");
            return;
        }
        String body=InventoryService.JSON.toJson(Map.of("channel",channel,"sender",username,
                "id",from.id,"recipient",recipient==null?"":recipient,"text",text));
        for (var peer:sessions.values()) {
            if (peer.transferring || peer.expires!=0 || !peer.channels.contains(channel)) continue;
            if (channel.equals("party") && Social.party(peer)!=Social.party(from)) continue;
            if (channel.equals("local") && !peer.region.equals(from.region)) continue;
            if (recipientSession!=null && peer!=from && peer!=recipientSession) continue;
            json(peer,MessageType.CHAT_MESSAGE,body);
        }
    }

    private void handle(ClientConnection connection, Packet packet) {
        var key = connection.getConnectionId();
        var session = sessions.get(key);
        var data = ByteBuffer.wrap(packet.payload());
        var type = packet.header().messageType();
        // Rejection belongs to the acknowledged command, never the next one.
        if (session != null) session.rejected=false;
        if (session == null && type == MessageType.RESUME) {
            if (connection.getSessionState() == SessionState.CONNECTED && data.remaining() == 32) {
                for (var candidate : sessions.values()) {
                    if (candidate.ticket != null && !candidate.transferring &&
                            java.security.MessageDigest.isEqual(candidate.ticket, packet.payload())) {
                        attach(candidate, connection, packet.header().sequence());
                        return;
                    }
                }
            }
            connection.disconnect();
            return;
        }
        if (session == null) {
            try { lobby(connection, type, packet.header().sequence(), data); }
            catch (ProtocolException badPacket) { connection.disconnect(); }
            catch (SQLException e) { e.printStackTrace(); connection.disconnect(); }
            return;
        } else if (type == MessageType.SIGN_OUT) {
            sessions.remove(key);
            retire(session);
            connection.disconnect();
            return;
        } else if (type == MessageType.SESSION_TICKET && !data.hasRemaining()) {
            session.ack = packet.header().sequence();
            if (session.ticket == null) session.ticket = random.generateSeed(32);
            connection.send(Packet.create(packet.header().sequence(), type, session.ticket));
            return;
        } else if (session.transferring) {
            // Ignore queued actions from the old scene until the new one takes over.
            if (type == MessageType.ZONE_READY && data.remaining() == 1 &&
                    (data.get() & 255) == Regions.code(session.region)) {
                session.transferring = false;
                if(battles.containsKey(session.region)) battles.get(session.region).heroes.put(session.id,session.hero);
                session.ack = packet.header().sequence();
            }
            return;
        } else if (type==MessageType.ARENA_REQUEST) {
            session.ack=packet.header().sequence();
            arena.request(session,data,loop.getTickCount());
            return;
        } else if (session.match!=null && (session.viewing || session.match.exit!=0 ||
                loop.getTickCount()<session.match.start || !switch(type) {
                    case MOVE_TO_REQUEST, STOP_REQUEST, TARGET_ENTITY_REQUEST, ATTACK_TARGET_REQUEST,
                            USE_GEAR_SKILL_REQUEST, CHAT_REQUEST -> true;
                    default -> false;
                })) {
            session.ack=packet.header().sequence();
            if(type==MessageType.INVENTORY_REQUEST && !session.viewing) inventory(session,"Equipment locked during match.");
            return;
        } else if (type==MessageType.CHAT_REQUEST) {
            session.ack=packet.header().sequence();
            chat(session,packet.payload());
            return;
        } else if(session.hero.hp<=0) {
            session.ack=packet.header().sequence();
            if(type==MessageType.INVENTORY_REQUEST) inventory(session,"Defeated");
            if(type==MessageType.TELEPORT_REQUEST) {
                var response=ByteBuffer.allocate(64).put((byte)0);
                PacketEncoder.writeString(response,"Defeated");
                send(connection,session.ack,MessageType.ZONE_UPDATE,response);
            }
            return;
        } else if(type==MessageType.AUCTION_HISTORY_REQUEST) {
            session.ack=packet.header().sequence();
            if(packet.payload().length>256 || loop.getTickCount()<session.nextHistory) return;
            session.nextHistory=loop.getTickCount()+10;
            try {
                record Query(String key,int tier,int days) {}
                var q=InventoryService.JSON.fromJson(new String(packet.payload(),StandardCharsets.UTF_8),Query.class);
                if(q==null || q.key()==null || !world.nearService(session.id,104) || activeCombat(session)) return;
                InventoryService.definition(q.key(),q.tier());
                var history=store.auction.history(q.key(),q.tier(),q.days());
                json(session,MessageType.AUCTION_HISTORY,InventoryService.JSON.toJson(history));
            } catch(JsonParseException | IllegalArgumentException ignored) {
                // Invalid parameters must not alter escrow or pending inventory requests.
            } catch(SQLException e) {
                System.err.println("Auction history unavailable: "+e.getMessage());
            }
            return;
        } else if(type==MessageType.SOCIAL_REQUEST) {
            session.ack=packet.header().sequence();
            if(packet.payload().length<=1024) social.request(session,new String(packet.payload(),StandardCharsets.UTF_8),
                    battles.get(session.region),loop.getTickCount(),sessions.values());
            return;
        } else if(type==MessageType.DUEL_REQUEST || type==MessageType.DUEL_RESPONSE) {
            session.ack=packet.header().sequence();
            var battle=battles.get(session.region);
            battle.now=loop.getTickCount();
            if(type==MessageType.DUEL_REQUEST && data.remaining()==4)
                battle.challenge(session.hero,data.getInt());
            else if(type==MessageType.DUEL_RESPONSE && data.remaining()==5)
                battle.answer(session.hero,data.getInt(),data.get()==1);
            return;
        } else if(type==MessageType.GATHER_RESOURCE_REQUEST && data.remaining()==4) {
            session.ack=packet.header().sequence();
            var battle=battles.get(session.region);
            battle.now=loop.getTickCount();
            battle.gathering.request(battle,session.hero,data.getInt());
            return;
        } else if(type==MessageType.OPEN_NPC_REQUEST || type==MessageType.QUEST_ACCEPT_REQUEST
                || type==MessageType.QUEST_COMPLETE_REQUEST) {
            session.ack=packet.header().sequence();
            if(session.hero.combat(loop.getTickCount())==2) session.inventory.quests().reject("Finish combat before talking.");
            else questRequest(session,type,packet.payload());
            return;
        } else if(type==MessageType.TARGET_ENTITY_REQUEST || type==MessageType.ATTACK_TARGET_REQUEST || type==MessageType.USE_GEAR_SKILL_REQUEST) {
            session.ack=packet.header().sequence();
            var battle=battles.get(session.region);
            if(battle==null) return;
            battle.now=loop.getTickCount();
            // A chase or rejected skill has no cast event. Flush on the next
            // combat step, keeping both duel participants on the same ticks.
            if(type!=MessageType.TARGET_ENTITY_REQUEST) combatReplies.add(session.region);
            if(type==MessageType.TARGET_ENTITY_REQUEST && data.remaining()==4)
                battle.inspect(session.hero,data.getInt());
            else if(type==MessageType.ATTACK_TARGET_REQUEST && data.remaining()==4)
                battle.select(session.hero,data.getInt());
            else if(type==MessageType.USE_GEAR_SKILL_REQUEST && (data.remaining()==5 || data.remaining()==9)) {
                int slot=Byte.toUnsignedInt(data.get());
                int dx=data.getShort(), dz=data.getShort();
                // Facing is only a fallback before the first accepted move.
                if(!session.hero.hasHeading) {
                    session.hero.dx=dx;
                    session.hero.dz=dz;
                }
                // Legacy and untargeted requests have no selection assertion.
                session.rejected = slot==0 || !(data.hasRemaining()
                        ? battle.useOn(session.hero,slot,data.getInt())
                        : battle.use(session.hero,slot));
            }
            return;
        } else if (type == MessageType.TELEPORT_REQUEST) {
            travel(session,data,packet.header().sequence());
            return;
        } else if (type == MessageType.INVENTORY_REQUEST) {
            session.ack = packet.header().sequence();
            if (!data.hasRemaining()) {
                inventory(session, "");
                syncMarket(session);
                for (var peer : sessions.values())
                    if (peer.region.equals(session.region)) appearance(session,peer);
                return;
            }
            var before = session.inventory.equipment();
            String message = session.inventory.request(new String(packet.payload(), StandardCharsets.UTF_8),session.hero.combat(loop.getTickCount()));
            var settlement = session.inventory.takeSettlement();
            if (settlement != null) publish(session,settlement);
            else inventory(session,message);
            if (!before.equals(session.inventory.equipment())) {
                if(battles.containsKey(session.region)) battles.get(session.region).cancel(session.hero);
                session.hero.equip(loop.getTickCount());
                for (var peer : sessions.values())
                    if (peer != session && peer.region.equals(session.region)) appearance(peer,session);
            }
            return;
        } else if (type == MessageType.MOVE_TO_REQUEST && data.remaining() == 12) {
            terrainClick(session,data,packet.header().sequence());
            return;
        } else if (type == MessageType.MOVE_TO_REQUEST && data.remaining() == 8) {
            var goal = new WorldPosition(data.getInt(), data.getInt());
            session.rejected = !battles.get(session.region).move(session.hero,goal,loop.getTickCount());
        } else if (type == MessageType.STOP_REQUEST && !data.hasRemaining()) {
            if(session.hero.work!=null) battles.get(session.region).cancel(session.hero);
            session.rejected = world.stop(session.id, loop.getTickCount()) != World.Result.STOPPED;
        } else {
            connection.disconnect();
            return;
        }
        session.ack = packet.header().sequence();
    }

    private void questRequest(Session session, MessageType type, byte[] payload) {
        try {
            if (payload.length > 4096) throw new IllegalArgumentException("Quest request was too large.");
            var body = InventoryService.JSON.fromJson(new String(payload, StandardCharsets.UTF_8), JsonObject.class);
            if (body == null) throw new IllegalArgumentException("Quest request was invalid.");
            int npc = questInt(body, "npc");
            if (type == MessageType.OPEN_NPC_REQUEST) {
                if (!world.nearNpc(session.id, npc)) throw new IllegalArgumentException("Move closer to that NPC.");
                loop.enqueueEvent(new NpcTalkRequestedEvent(session.inventory.quests(), npc));
                return;
            }
            String quest = questString(body, "quest");
            int revision = questInt(body, "rev");
            if (revision != questCatalog.revision())
                throw new IllegalArgumentException("Quest menu changed. Reopen it and try again.");
            if (!world.nearNpc(session.id, npc)) throw new IllegalArgumentException("Move closer to that NPC.");
            if (type == MessageType.QUEST_ACCEPT_REQUEST)
                loop.enqueueEvent(new QuestAcceptRequestedEvent(session.inventory.quests(), quest, npc));
            else
                loop.enqueueEvent(new QuestTurnInRequestedEvent(session.inventory.quests(), quest, npc));
        } catch (IllegalArgumentException | JsonParseException e) {
            session.inventory.quests().reject(e instanceof JsonParseException ? "Quest request was invalid." : e.getMessage());
        }
    }

    private static int questInt(JsonObject body, String name) {
        var value = body.get(name);
        if (value == null || !value.isJsonPrimitive() || !value.getAsJsonPrimitive().isNumber())
            throw new IllegalArgumentException("Quest request is missing " + name + ".");
        return value.getAsInt();
    }

    private static String questString(JsonObject body, String name) {
        var value = body.get(name);
        if (value == null || !value.isJsonPrimitive() || !value.getAsJsonPrimitive().isString())
            throw new IllegalArgumentException("Quest request is missing " + name + ".");
        return value.getAsString();
    }

    private final java.security.SecureRandom random = new java.security.SecureRandom();

    private void attach(Session s, ClientConnection next, int sequence) {
        var old = s.connection;
        next.setAccountId(old.getAccountId());
        next.setUsername(old.getUsername());
        next.setCharacterName(old.getCharacterName());
        next.setSessionState(SessionState.IN_WORLD);
        sessions.remove(old.getConnectionId());
        s.connection = next;
        s.expires = 0;
        s.ack = sequence;
        s.rejected = false;
        s.initial = true;
        s.questStamp = "";
        s.bagRev = -1;
        sessions.put(next.getConnectionId(), s);
        arena.sync(s);
        old.disconnect(); // A half-open socket may still be waiting for TCP timeout.
    }

    private void retire(Session s) {
        social.retire(s);
        arena.retire(s);
        save(List.of(s));
        leaveBattle(s);
        world.despawn(s.id);
    }

    @Override public void onDisconnect(ClientConnection connection) {
        loop.enqueueCommand(() -> {
            var key = connection.getConnectionId();
            pending.remove(key);
            deniedEntry.remove(key);
            var session = sessions.get(key);
            if (session == null) return;
            if (session.ticket != null && !session.transferring) {
                // Keep simulating the hero, including damage, while the link recovers.
                session.expires = loop.getTickCount() + 1500;
            } else {
                sessions.remove(key);
                retire(session);
            }
        });
    }

    private byte[] monsters(long tick,MonsterPopulation population) {
        var views=population.snapshot();
        var body=ByteBuffer.allocate(65527);
        body.putLong(tick).putShort((short)views.size());
        for(var mob:views) {
            var p=mob.position();
            body.putInt(mob.id()).putInt(mob.target()).putInt(p.x()).putInt(p.height()).putInt(p.y());
            PacketEncoder.writeString(body,mob.species());
        }
        return Arrays.copyOf(body.array(),body.position());
    }

    /** Called only by server-side game events on the loop thread. */
    public boolean monsterDied(String region,int id,long tick) {
        var population=populations.get(region);
        return population!=null && population.died(id,tick);
    }

    public List<Map<String,Object>> dashboardPlayers() { return dashboardPlayers; }
    public List<Map<String,Object>> dashboardMonsters() { return dashboardMonsters; }
    public List<String> editorRegions() {
        return Regions.ALL.stream().filter(populations::containsKey).toList();
    }
    public Map<String,Object> editorMap(String region) {
        var map=world.map(region);
        var population=populations.get(region);
        var resources=battles.get(region).gathering;
        var cells=map.walkableSurfaces().stream()
                .map(p->new int[]{p.x(),p.y(),p.height(),population.permitsSpawn(p)?1:resources.originalSite(p)?2:0}).toList();
        var names=new TreeMap<String,String>();
        Battle.MODELS.forEach((key,model)->names.put(key,model.get("name").getAsString()));
        return Map.of("monsterNames",names,"region",region, "step",map.cellMillimetres(), "cells",cells,
                "layout",population.editorLayout(),"resources",resources.editorLayout(),"npcs",world.npcs(region).editor());
    }

    public Map<String,Object> saveNpcs(String region,NpcLayout.Draft draft) throws java.io.IOException {
        return world.npcs(region).save(draft);
    }

    public Map<String,Object> saveResources(String region,com.google.gson.JsonObject body) throws java.io.IOException {
        return battles.get(region).gathering.saveLayout(InventoryService.JSON.fromJson(body,Gathering.Layout.class));
    }

    public Map<String,Object> saveEditor(String region,MonsterPopulation.Layout layout) throws java.io.IOException {
        return populations.get(region).saveLayout(layout);
    }

    private volatile Map<String,Map<String,Object>> editorLive=Map.of();
    public Map<String,Object> editorLive(String region) {
        return editorLive.getOrDefault(region,Map.of("tick",0,"actors",List.of()));
    }

    public long dashboardTick() { return dashboardTick; }
    public Map<String,Object> dashboardLiveCharacter(int id) { return dashboardLiveCharacters.get(id); }

    @SuppressWarnings("unchecked")
    private void publishDashboardState(long tick) {
        var players=new ArrayList<Map<String,Object>>();
        var characters=new LinkedHashMap<Integer,Map<String,Object>>();
        for(var s:sessions.values()) {
            var point=world.snapshot(s.id);
            if(point==null) continue;
            var p=point.position();
            Map<String,Object> inventory=InventoryService.JSON.fromJson(s.inventory.snapshot(""),Map.class);
            Map<String,Object> state=(Map<String,Object>)inventory.getOrDefault("state",Map.of());
            var row=new LinkedHashMap<String,Object>();
            row.put("character_id",s.id); row.put("account_id",s.connection.getAccountId());
            row.put("username",s.connection.getUsername()); row.put("name",s.connection.getCharacterName());
            row.put("region",s.region); row.put("x",p.x()/1000.0); row.put("z",p.y()/1000.0);
            row.put("height",p.height()/1000.0); row.put("moving",point.moving());
            if(s.expires==0) s.connection.sampleNetwork(row);
            row.put("movement_owner",point.owner().name()); row.put("connection_state",s.transferring?"travelling":"in world");
            row.put("gold",state.getOrDefault("gold",0)); row.put("bank_gold",state.getOrDefault("bank_gold",0));
            row.put("hp",s.hero.hp); row.put("max_hp",s.hero.max); row.put("inventory",state);
            row.put("equipment",s.inventory.equipment()); row.put("stats",new TreeMap<>(s.hero.stats)); row.put("online",true);
            players.add(row); characters.put(s.id,Map.copyOf(row));
        }
        var monsters=new ArrayList<Map<String,Object>>();
        for(var entry:populations.entrySet()) for(var mob:entry.getValue().snapshot()) {
            var p=mob.position(); var row=new LinkedHashMap<String,Object>();
            row.put("region",entry.getKey()); row.put("entity_id",mob.id()); row.put("species",mob.species());
            row.put("x",p.x()/1000.0); row.put("z",p.y()/1000.0); row.put("height",p.height()/1000.0);
            row.put("target",mob.target()); monsters.add(row);
        }
        var frames=new HashMap<String,Map<String,Object>>();
        for(String region:populations.keySet()) {
            var actors=new ArrayList<Map<String,Object>>();
            for(var p:players) if(region.equals(p.get("region")))
                actors.add(Map.of("kind","player","id",p.get("character_id"),"name",p.get("name"),
                        "x",p.get("x"),"z",p.get("z"),"height",p.get("height")));
            for(var m:monsters) if(region.equals(m.get("region")))
                actors.add(Map.of("kind","monster","id",m.get("entity_id"),"species",m.get("species"),
                        "x",m.get("x"),"z",m.get("z"),"height",m.get("height"),"target",m.get("target")));
            for(var n:battles.get(region).gathering.nodes) if(n.hp>0) {
                var p=n.point();
                actors.add(Map.of("kind","resource","id",n.id,"species",n.kind,"hp",n.hp,
                        "x",p.x()/1000.,"z",p.y()/1000.,"height",p.height()/1000.));
            }
            frames.put(region,Map.of("tick",tick,"actors",List.copyOf(actors)));
        }
        editorLive=frames;
        dashboardPlayers=List.copyOf(players);
        dashboardMonsters=List.copyOf(monsters);
        dashboardLiveCharacters=Map.copyOf(characters);
        dashboardTick=tick;
    }

    private QuestCatalog.Refs questReferences() {
        var npcs = new TreeSet<String>();
        for (var region : Regions.ALL) {
            var layout = world.npcs(region);
            if (layout == null) continue;
            for (var row : layout.rows()) npcs.add(region + ":" + row.id());
        }
        return new QuestCatalog.Refs(Set.copyOf(npcs), InventoryService.questItemKeys(), questMonsters().keySet());
    }

    private Map<String,String> questMonsters() {
        var names = new TreeMap<String,String>();
        Battle.MODELS.forEach((key, model) -> names.put(key, model.get("name").getAsString()));
        return names;
    }

    private String npcLabel(String region, int id) {
        var layout = world.npcs(region);
        return layout == null ? region + " · NPC " + id : layout.label(id);
    }

    public Map<String,Object> questAdminData() throws SQLException {
        var out = new LinkedHashMap<String,Object>();
        out.put("revision", questCatalog.revision());
        out.put("quests", questCatalog.rawQuests());
        out.put("active", store.activeQuestCounts());
        var npcs = new ArrayList<Map<String,Object>>();
        for (var region : Regions.ALL) {
            var layout = world.npcs(region);
            if (layout == null) continue;
            for (var row : layout.rows()) {
                var npc = new LinkedHashMap<String,Object>();
                npc.put("region", region); npc.put("id", row.id()); npc.put("label", layout.label(row.id()));
                npcs.add(npc);
            }
        }
        out.put("npcs", npcs);
        var items = InventoryService.questItemKeys().stream().map(key -> Map.<String,Object>of(
                "key", key, "label", itemLabel(key))).sorted(Comparator.comparing(row -> String.valueOf(row.get("label")))).toList();
        out.put("items", items);
        out.put("monsters", questMonsters().entrySet().stream().map(entry -> Map.<String,Object>of(
                        "key", entry.getKey(), "label", entry.getValue()))
                .sorted(Comparator.comparing(row -> String.valueOf(row.get("label")))).toList());
        out.put("resources", List.of(Map.of("key", "wood", "label", "Wood"), Map.of("key", "ore", "label", "Ore")));
        var voices = new ArrayList<Map<String,Object>>();
        for (var voice : questCatalog.voiceEntries()) {
            if (voice.get("speaker") instanceof QuestCatalog.NpcRef speaker)
                voice.put("speaker_label", npcLabel(speaker.region(), speaker.npc()));
            voices.add(voice);
        }
        out.put("voice", voices);
        return out;
    }

    private static String itemLabel(String key) {
        if (InventoryService.GEAR.has(key)) try {
            return InventoryService.GEAR.getAsJsonObject(key).getAsJsonObject("tiers")
                    .getAsJsonObject("1").get("name").getAsString();
        } catch (RuntimeException ignored) { }
        return Arrays.stream(key.split("_")).map(word -> word.isEmpty() ? word
                : Character.toUpperCase(word.charAt(0)) + word.substring(1)).collect(Collectors.joining(" "));
    }

    public Map<String,Object> adminSaveQuest(JsonObject request) throws Exception {
        try {
            return adminCall(() -> {
                if (request == null || !request.has("id") || request.get("id").isJsonNull() || !request.has("quest")
                        || !request.get("quest").isJsonObject() || !request.has("revision"))
                    throw new IllegalArgumentException("Quest save needs id, revision and quest.");
                var id = request.get("id").getAsString();
                var quest = request.getAsJsonObject("quest");
                int expected = request.get("revision").getAsInt();
                return questCatalog.saveQuest(id, quest, expected, questReferences(), store.activeQuestPlayers(id));
            });
        } catch (ExecutionException error) {
            if (error.getCause() instanceof Exception cause) throw cause;
            throw error;
        }
    }

    public java.nio.file.Path questVoiceFile(String quest, String slot) {
        for (var voice : questCatalog.voiceEntries()) {
            if (quest.equals(voice.get("quest")) && slot.equals(voice.get("slot")))
                return QuestCatalog.RUNTIME_VOICE.resolve(String.valueOf(voice.get("runtime"))).normalize();
        }
        return null;
    }

    private <T> T adminCall(Callable<T> action) throws Exception {
        var result=new CompletableFuture<T>();
        loop.enqueueCommand(() -> {
            try { result.complete(action.call()); }
            catch(Throwable error) { result.completeExceptionally(error); }
        });
        return result.get(6,TimeUnit.SECONDS);
    }

    public String adminGiveItem(int character,String key,int tier,int count) throws Exception {
        return adminCall(() -> {
            if(store.dashboardCharacter(character)==null) return "Character not found.";
            Session online=sessions.values().stream().filter(s->s.id==character).findFirst().orElse(null);
            InventoryService bag=online==null?new InventoryService(character,world,store):online.inventory;
            String error=bag.adminGiveItem(key,tier,count);
            if(error.isEmpty() && online!=null) inventory(online,"Dashboard granted "+key+" T"+tier+".");
            return error.isEmpty()?"Item granted.":error;
        });
    }

    public String adminAdjustGold(int character,long amount) throws Exception {
        return adminCall(() -> {
            if(store.dashboardCharacter(character)==null) return "Character not found.";
            Session online=sessions.values().stream().filter(s->s.id==character).findFirst().orElse(null);
            InventoryService bag=online==null?new InventoryService(character,world,store):online.inventory;
            String error=bag.adminAdjustGold(amount);
            if(error.isEmpty() && online!=null) inventory(online,"Dashboard adjusted gold.");
            return error.isEmpty()?"Gold updated.":error;
        });
    }

    public String adminEditGear(String key,int tier,String name,JsonObject stats) throws Exception {
        return adminCall(() -> {
            try {
                InventoryService.editGearTier(key,tier,name,stats);
                for(var s:sessions.values()) s.hero.equip(loop.getTickCount());
                return "Saved item definition to data/equipment.json. Restart clients to refresh their local item names and stats.";
            } catch(IllegalArgumentException | java.io.IOException error) { return error.getMessage(); }
        });
    }

    @Override public void onTick(long tick) {
        sessions.values().removeIf(s -> {
            if (s.expires == 0 || tick < s.expires) return false;
            retire(s);
            return true;
        });
        social.tick(tick,battles);
        arena.before(tick);
        if(tick%20==0 || dashboardTick==0) publishDashboardState(tick);
        if (tick % 200 == 0) save(sessions.values());
        for(var entry:populations.entrySet()) {
            var players=new ArrayList<World.Snapshot>();
            for(var s:sessions.values()) if(!s.transferring && s.hero.hp>0 && s.hero.count("stealth")==0 && entry.getKey().equals(s.region))
                players.add(world.snapshot(s.id));
            entry.getValue().advance(tick,players);
            if(tick%Battle.STEP_TICKS==0 && battles.get(entry.getKey()).heroes.isEmpty())
                battles.get(entry.getKey()).gathering.respawn(tick);
        }
        if(tick%Battle.STEP_TICKS==0) for(var battle:battles.values())
            if(!battle.heroes.isEmpty() || battle.region.equals("dragon_lair") && battle.population!=null) battle.step(tick);
        arena.after(tick);
        if (tick % 5 != 0 || sessions.isEmpty()) return;
        var updates=new HashMap<String,byte[]>();
        var regions = new HashMap<String, List<World.Snapshot>>();
        for (var s : sessions.values())
            if(!s.viewing) regions.computeIfAbsent(s.region, k -> new ArrayList<>()).add(world.snapshot(s.id));
        for (var s : sessions.values()) {
            if (s.transferring || s.expires != 0) continue;
            var peers = regions.get(s.region);
            if(s.viewing) {
                peers=new ArrayList<>(peers);
                peers.add(world.snapshot(s.id));
            }
            var data = ByteBuffer.allocate(15 + peers.size() * 17);
            data.putLong(tick).putInt(s.id).put((byte)(s.rejected ? 1 : 0)).putShort((short) peers.size());
            for (var peer : peers) {
                var p = peer.position();
                data.putInt((int) peer.id()).putInt(p.x()).putInt(p.height()).putInt(p.y())
                        .put((byte)(peer.moving() ? 1 : 0));
            }
            try {
                s.connection.send(Packet.create(s.ack, MessageType.ENTER_WORLD_SNAPSHOT, data.array()));
                if(s.initial && Social.party(s)!=null) social.roster(s);
                var layout=world.npcs(s.region);
                if(layout!=null) {
                    var packet=layout.packet();
                    if(s.initial || !packet.equals(s.npcPacket)) {
                        json(s,MessageType.NPC_LAYOUT,packet);
                        s.npcPacket=packet;
                    }
                }
                if (populations.containsKey(s.region) && (tick%10==0 || s.initial)) {
                    var shared=updates.computeIfAbsent(s.region,r->monsters(tick,populations.get(r)));
                    s.connection.send(Packet.create(s.ack,MessageType.MONSTER_SNAPSHOT,shared));
                }
                var battle=battles.get(s.region);
                if(battle!=null && (tick%10==0 || s.initial || combatReplies.contains(s.region) || !battle.events.isEmpty())) {
                    var body=InventoryService.JSON.toJson(battle.frame(s.hero)).getBytes(StandardCharsets.UTF_8);
                    for(int offset=0;offset<body.length;offset+=48000) {
                        int end=Math.min(body.length,offset+48000);
                        var type=end==body.length?MessageType.COMBAT_UPDATE:MessageType.COMBAT_FRAGMENT;
                        s.connection.send(Packet.create(s.ack,type,Arrays.copyOfRange(body,offset,end)));
                    }
                    if(s.hero.loot) { s.hero.loot=false; inventory(s,""); }
                }
                if (s.initial) {
                    s.initial = false;
                    appearance(s,s);
                    if(s.match==null) {
                        inventory(s,"");
                        syncMarket(s);
                    }
                    for (var peer : sessions.values()) {
                        if (peer == s || peer.viewing || !peer.region.equals(s.region)) continue;
                        appearance(s,peer);
                        if(!s.viewing) appearance(peer,s);
                    }
                } else if (tick % 15 == 0) {
                    if (s.inventory.expired()) {
                        try {
                            s.inventory.expire();
                            inventory(s,"");
                        } catch (SQLException e) { e.printStackTrace(); }
                    } else ground(s,false);
                }
                if (s.bagRev != s.inventory.revision()) inventory(s, "");
                var questStamp = s.inventory.quests().stamp();
                if (!questStamp.equals(s.questStamp)) {
                    s.questStamp = questStamp;
                    json(s, MessageType.QUEST_UPDATE, s.inventory.quests().view());
                }
            } catch (WebsocketNotConnectedException closed) {
                // onDisconnect cleans up.
            }
        }
        combatReplies.clear();
        for(var battle:battles.values()) battle.events.clear();
    }
}
