package com.example.mmo.network;

import com.example.mmo.protocol.Packet;
import com.example.mmo.protocol.PacketEncoder;
import org.java_websocket.WebSocket;

import java.util.UUID;

public final class WebSocketClientConnection implements ClientConnection {
    private final UUID connectionId;
    private final WebSocket webSocket;
    private final PacketEncoder packetEncoder;
    private SessionState sessionState;
    private String username;
    private String characterName;
    private long accountId;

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
