package com.example.mmo.network;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

public final class ConnectionRegistry {
    private final Map<UUID, ClientConnection> connections = new ConcurrentHashMap<>();

    public void register(ClientConnection connection) {
        if (connection == null) {
            throw new IllegalArgumentException("connection is required");
        }
        connections.put(connection.getConnectionId(), connection);
    }

    public void remove(UUID connectionId) {
        if (connectionId == null) {
            throw new IllegalArgumentException("connectionId is required");
        }
        connections.remove(connectionId);
    }

    public ClientConnection find(UUID connectionId) {
        if (connectionId == null) {
            throw new IllegalArgumentException("connectionId is required");
        }
        return connections.get(connectionId);
    }

    public List<ClientConnection> listActiveConnections() {
        return new ArrayList<>(connections.values());
    }
}
