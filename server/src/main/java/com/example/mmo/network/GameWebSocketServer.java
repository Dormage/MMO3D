package com.example.mmo.network;

import com.example.mmo.application.CommandDispatcher;
import com.example.mmo.protocol.Packet;
import com.example.mmo.protocol.PacketDecoder;
import com.example.mmo.protocol.PacketEncoder;
import com.example.mmo.protocol.ProtocolException;
import org.java_websocket.WebSocket;
import org.java_websocket.framing.Framedata;
import org.java_websocket.handshake.ClientHandshake;
import org.java_websocket.server.WebSocketServer;

import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class GameWebSocketServer extends WebSocketServer {
    private static final Logger LOGGER = Logger.getLogger(GameWebSocketServer.class.getName());

    private final ConnectionRegistry connectionRegistry;
    private final CommandDispatcher commandDispatcher;
    private final PacketDecoder packetDecoder;
    private final PacketEncoder packetEncoder;
    private final Map<WebSocket, UUID> connectionIdsByWebSocket;
    private final CountDownLatch startupLatch;
    private volatile Exception startupException;
    private volatile boolean started;

    public GameWebSocketServer(
            InetSocketAddress address,
            ConnectionRegistry connectionRegistry,
            CommandDispatcher commandDispatcher,
            PacketDecoder packetDecoder,
            PacketEncoder packetEncoder
    ) {
        super(address, 2);
        setReuseAddr(true);
        setTcpNoDelay(true);
        if (connectionRegistry == null) {
            throw new IllegalArgumentException("connectionRegistry is required");
        }
        if (commandDispatcher == null) {
            throw new IllegalArgumentException("commandDispatcher is required");
        }
        if (packetDecoder == null) {
            throw new IllegalArgumentException("packetDecoder is required");
        }
        if (packetEncoder == null) {
            throw new IllegalArgumentException("packetEncoder is required");
        }
        this.connectionRegistry = connectionRegistry;
        this.commandDispatcher = commandDispatcher;
        this.packetDecoder = packetDecoder;
        this.packetEncoder = packetEncoder;
        this.connectionIdsByWebSocket = new ConcurrentHashMap<>();
        this.startupLatch = new CountDownLatch(1);
    }

    public void startAndWait() throws InterruptedException {
        start();
        if (!startupLatch.await(2, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Timed out waiting for WebSocket server to start on port " + getPort() + " on " + getAddress().getHostString());
        }
        if (startupException != null) {
            throw new IllegalStateException("Failed to start WebSocket server on port " + getPort(), startupException);
        }
    }

    @Override
    public void onOpen(WebSocket conn, ClientHandshake handshake) {
        WebSocketClientConnection clientConnection = new WebSocketClientConnection(conn, packetEncoder);
        connectionRegistry.register(clientConnection);
        connectionIdsByWebSocket.put(conn, clientConnection.getConnectionId());
        LOGGER.info("Client connected: " + clientConnection.getConnectionId());
    }

    @Override
    public void onWebsocketPong(WebSocket socket, Framedata frame) {
        super.onWebsocketPong(socket,frame);
        UUID id=connectionIdsByWebSocket.get(socket);
        if(id!=null && connectionRegistry.find(id) instanceof WebSocketClientConnection client)
            client.pong(frame.getPayloadData());
    }

    @Override
    public void onClose(WebSocket conn, int code, String reason, boolean remote) {
        UUID connectionId = connectionIdsByWebSocket.remove(conn);
        if (connectionId != null) {
            ClientConnection clientConnection = connectionRegistry.find(connectionId);
            if (clientConnection != null) {
                commandDispatcher.onDisconnect(clientConnection);
            }
            connectionRegistry.remove(connectionId);
            LOGGER.info("Client disconnected: " + connectionId);
        }
    }

    @Override
    public void onMessage(WebSocket conn, String message) {
        LOGGER.warning("Ignoring text WebSocket message");
    }

    @Override
    public void onMessage(WebSocket conn, ByteBuffer message) {
        UUID connectionId = connectionIdsByWebSocket.get(conn);
        if (connectionId == null) {
            LOGGER.warning("Received binary message from unregistered connection");
            return;
        }

        ClientConnection clientConnection = connectionRegistry.find(connectionId);
        if (clientConnection == null) {
            LOGGER.warning("Received binary message for missing connection: " + connectionId);
            return;
        }

        try {
            byte[] bytes = new byte[message.remaining()];
            message.get(bytes);
            Packet packet = packetDecoder.decode(bytes);
            commandDispatcher.dispatch(clientConnection, packet);
        } catch (ProtocolException exception) {
            LOGGER.log(Level.WARNING, "Malformed packet from connection " + connectionId, exception);
        }
    }

    @Override
    public void onError(WebSocket conn, Exception ex) {
        if (!started) {
            startupException = ex;
            startupLatch.countDown();
        }
        LOGGER.log(Level.WARNING, "WebSocket error", ex);
    }

    @Override
    public void onStart() {
        started = true;
        startupLatch.countDown();
        LOGGER.info("WebSocket server started on port " + getPort() + " on " + getAddress().getHostString());
    }
}
