package com.example.mmo.application;

import com.example.mmo.network.ClientConnection;
import com.example.mmo.protocol.Packet;

public interface CommandDispatcher {
    void dispatch(ClientConnection connection, Packet packet);

    default void onDisconnect(ClientConnection connection) {
    }
}
