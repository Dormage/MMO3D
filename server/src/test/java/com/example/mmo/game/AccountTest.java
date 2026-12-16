package com.example.mmo.game;

import com.example.mmo.application.MovementDispatcher;
import com.example.mmo.game.navigation.NavigationMap;
import com.example.mmo.network.*;
import com.example.mmo.persistence.PlayerStore;
import com.example.mmo.protocol.*;
import com.example.mmo.server.event.ServerEventContext;
import java.nio.*;
import java.nio.file.*;
import java.util.*;

public final class AccountTest {
    private static class Client implements ClientConnection {
        final UUID key = UUID.randomUUID();
        SessionState state = SessionState.CONNECTED;
        long account;
        String username, name;
        Packet last;
        boolean closed;
        public void send(Packet packet) { last = packet; }
        public void disconnect() { closed = true; }
        public UUID getConnectionId() { return key; }
        public long getAccountId() { return account; }
        public void setAccountId(long id) { account = id; }
        public SessionState getSessionState() { return state; }
        public void setSessionState(SessionState s) { state = s; }
        public String getUsername() { return username; }
        public void setUsername(String value) { username = value; }
        public String getCharacterName() { return name; }
        public void setCharacterName(String value) { name = value; }
    }

    private final World world;
    private final GameLoop loop;
    private final PlayerStore store;
    private final MovementDispatcher dispatcher;

    AccountTest(Path file, Map<String, NavigationMap> maps) throws Exception {
        world = new World(maps);
        loop = new GameLoop(new ServerEventContext(world));
        store = new PlayerStore(file);
        dispatcher = new MovementDispatcher(loop, world, store);
        loop.addTickListener(dispatcher);
    }

    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    private void send(Client c, MessageType type, ByteBuffer body) {
        dispatcher.dispatch(c, Packet.create(1, type, Arrays.copyOf(body.array(), body.position())));
        loop.tick();
    }

    private Client login(String name, String password, boolean register, boolean success) throws Exception {
        var c = new Client();
        var body = ByteBuffer.allocate(128);
        PacketEncoder.writeString(body, name);
        PacketEncoder.writeString(body, password);
        send(c, register ? MessageType.REGISTER_REQUEST : MessageType.LOGIN_REQUEST, body);
        for (int i = 0; i < 500 && c.last == null; i++) {
            Thread.sleep(5);
            loop.tick();
        }
        check(c.last != null && !c.closed, "Missing login response");
        check(c.state == (success ? SessionState.AUTHENTICATED : SessionState.CONNECTED), "Authentication state");
        check(c.last.header().messageType() == (success ? MessageType.CHARACTER_LIST : MessageType.LOGIN_RESPONSE),
                "Login response type");
        return c;
    }

    private void enter(Client c, int id) {
        send(c, MessageType.ENTER_WORLD_REQUEST, ByteBuffer.allocate(4).putInt(id));
    }

    public static void main(String[] args) throws Exception {
        var file = Files.createTempDirectory(Path.of("build"), "accounts-").resolve("test.sqlite");
        var maps = Map.of("town", NavigationMap.load(Path.of("maps/town.nav")),
                "wetlands", NavigationMap.load(Path.of("maps/wetlands.nav")));
        int id;
        MovementState.Location saved;
        var first = new AccountTest(file, maps);
        try {
            var guest = new Client();
            first.enter(guest, 1);
            check(guest.closed && first.world.snapshot(1) == null, "Guest entered");
            var user = first.login("Ranger", "test-password", true, true);
            first.login("ranger", "other", true, false);
            first.login("Ranger", "wrong", false, false);
            check(first.store.list(user.account).getFirst().name().equals("Ranger"), "Starter");
            int ranger = first.store.list(user.account).getFirst().id();
            check(first.store.roster(user.account).getFirst().inventory() == null, "Preview wrote inventory");
            first.store.inventory(ranger, """
                    {"slots":{"main_hand":{"key":"scythe","tier":6},"helmet":{"key":"mail_coif","tier":3},
                    "0":{"key":"katana","tier":2}},"vault":{"0":{"key":"mace","tier":4}}}
                    """);
            var body = ByteBuffer.allocate(64);
            PacketEncoder.writeString(body, "Willow");
            first.send(user, MessageType.CREATE_CHARACTER, body.put((byte)2));
            id = first.store.list(user.account).get(1).id();
            var roster = ByteBuffer.wrap(user.last.payload());
            PacketDecoder.readString(roster);
            check(roster.get()==2 && roster.getInt()==ranger, "Roster order");
            check(PacketDecoder.readString(roster).equals("Ranger"), "Saved character");
            roster.get();
            check(roster.get()==2, "Only worn items");
            check(PacketDecoder.readString(roster).equals("helmet") && PacketDecoder.readString(roster).equals("mail_coif")
                    && roster.get()==3, "Saved armor");
            check(PacketDecoder.readString(roster).equals("main_hand") && PacketDecoder.readString(roster).equals("scythe")
                    && roster.get()==6, "Saved weapon");
            check(roster.getInt()==id && PacketDecoder.readString(roster).equals("Willow") && roster.get()==2,
                    "New character");
            check(roster.get()==1 && PacketDecoder.readString(roster).equals("main_hand")
                    && PacketDecoder.readString(roster).equals("arming_sword") && roster.get()==1 && !roster.hasRemaining(),
                    "Starter equipment");
            var stranger = first.login("Stranger", "other", true, true);
            first.enter(stranger, id);
            check(stranger.state == SessionState.AUTHENTICATED && first.world.snapshot(id) == null, "Foreign character");
            first.enter(user, id);
            check("Willow".equals(user.name), "Wrong character");
            var duplicate = first.login("Ranger", "test-password", false, true);
            first.enter(duplicate, id);
            check(duplicate.state == SessionState.AUTHENTICATED, "Duplicate entry");
            first.send(user, MessageType.MOVE_TO_REQUEST, ByteBuffer.allocate(8).putInt(-11250).putInt(-4750));
            for (int i = 0; i < 7; i++) first.loop.tick();
            saved = first.world.location(id);
            check(saved.progress() > 0, "Expected partial movement");
            first.send(user, MessageType.STOP_REQUEST, ByteBuffer.allocate(0));
            for (int i = 0; i < 201; i++) first.loop.tick();
            check(first.store.list(user.account).get(1).location().equals(saved), "Periodic save");
            first.send(user, MessageType.MOVE_TO_REQUEST, ByteBuffer.allocate(8).putInt(-11250).putInt(-4750));
            first.loop.tick();
            saved = first.world.location(id);
            first.dispatcher.onDisconnect(user);
            first.loop.tick();
            check(first.world.snapshot(id) == null, "Despawn");
            check(first.store.list(user.account).get(1).location().equals(saved), "Disconnect save");
        } finally { first.dispatcher.shutdown(); }
        var restart = new AccountTest(file, maps);
        try {
            var user = restart.login("Ranger", "test-password", false, true);
            restart.enter(user, id);
            check(restart.world.location(id).equals(saved), "Restore after reopening database");
            check(!restart.world.snapshot(id).moving(), "Old path resumed");
            restart.send(user, MessageType.MOVE_TO_REQUEST, ByteBuffer.allocate(8).putInt(-250).putInt(250));
            restart.loop.tick();
            check(!restart.world.location(id).equals(saved), "Cannot redirect after restore");
        } finally { restart.dispatcher.shutdown(); }
        check(new PlayerStore(file).list(1).get(1).location().equals(restart.world.location(id)), "Shutdown save");
        Files.delete(file);
        Files.delete(file.getParent());
        System.out.println("Login, ownership, selection, disconnect and restart checks passed");
    }
}
