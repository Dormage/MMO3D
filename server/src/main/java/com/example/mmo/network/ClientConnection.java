package com.example.mmo.network;

import com.example.mmo.protocol.Packet;

import java.util.UUID;

public interface ClientConnection {
    void send(Packet packet);

    void disconnect();

    SessionState getSessionState();

    void setSessionState(SessionState state);

    String getUsername();

    void setUsername(String username);

    String getCharacterName();

    void setCharacterName(String characterName);

    UUID getConnectionId();

    long getAccountId();

    void setAccountId(long accountId);
}
