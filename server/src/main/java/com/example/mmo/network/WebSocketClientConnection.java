package com.example.mmo.network;

import com.example.mmo.protocol.Packet;
import com.example.mmo.protocol.PacketEncoder;
import org.java_websocket.WebSocket;

import java.util.UUID;
import java.nio.ByteBuffer;
import java.util.Map;
import org.java_websocket.framing.PingFrame;
import org.java_websocket.exceptions.WebsocketNotConnectedException;

public final class WebSocketClientConnection implements ClientConnection {
    private final UUID connectionId;
    private final WebSocket webSocket;
    private final PacketEncoder packetEncoder;
    private SessionState sessionState;
    private String username;
    private String characterName;
    private long accountId;
    private long sent, received;
    private double rtt = -1, jitter;
    private boolean outstanding;

    public WebSocketClientConnection(WebSocket webSocket, PacketEncoder packetEncoder) {
        if (webSocket == null) {
            throw new IllegalArgumentException("webSocket is required");
        }
        if (packetEncoder == null) {
            throw new IllegalArgumentException("packetEncoder is required");
        }
        this.connectionId = UUID.randomUUID();
        this.webSocket = webSocket;
        this.packetEncoder = packetEncoder;
        this.sessionState = SessionState.CONNECTED;
        this.accountId = 0;
    }

    @Override
    public void send(Packet packet) {
        webSocket.send(packetEncoder.encode(packet));
    }

    // Standard WebSocket control frames. Match the echo to our own outstanding
    // probe, ignoring keepalives and stale pongs. Never wait on the game loop.
    synchronized void pong(ByteBuffer echo) {
        if (!outstanding || echo.remaining()!=8 || echo.getLong(echo.position())!=sent) return;
        received = System.nanoTime();
        double sample = (received-sent)/1e6;
        if (rtt>=0) jitter += (Math.abs(sample-rtt)-jitter)*0.25;
        rtt = sample;
        outstanding = false;
    }

    @Override
    public synchronized void sampleNetwork(Map<String,Object> row) {
        long now = System.nanoTime();
        if (rtt>=0) {
            row.put("rtt_ms", Math.round(rtt));
            row.put("jitter_ms", Math.round(jitter));
            row.put("sample_age_ms", (now-received)/1_000_000);
        }
        row.put("ws_buffered", webSocket.hasBufferedData());
        if (!webSocket.isOpen() || (sent!=0 && now-sent < (outstanding ? 5_000_000_000L : 1_000_000_000L))) return;
        var ping = new PingFrame();
        sent = now;
        outstanding = true;
        ping.setPayload(ByteBuffer.allocate(8).putLong(sent).flip());
        try { webSocket.sendFrame(ping); }
        catch (WebsocketNotConnectedException closed) { outstanding = false; }
    }

    @Override
    public void disconnect() {
        webSocket.close();
    }

    @Override
    public SessionState getSessionState() {
        return sessionState;
    }

    @Override
    public void setSessionState(SessionState state) {
        if (state == null) {
            throw new IllegalArgumentException("state is required");
        }
        this.sessionState = state;
    }

    @Override
    public String getUsername() {
        return username;
    }

    @Override
    public void setUsername(String username) {
        this.username = username;
    }

    @Override
    public String getCharacterName() {
        return characterName;
    }

    @Override
    public void setCharacterName(String characterName) {
        this.characterName = characterName;
    }

    @Override
    public UUID getConnectionId() {
        return connectionId;
    }

    @Override
    public long getAccountId() {
        return accountId;
    }

    @Override
    public void setAccountId(long accountId) {
        this.accountId = accountId;
    }
}
