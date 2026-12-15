package com.example.mmo.server.event.game;

import com.example.mmo.game.World;
import com.example.mmo.game.WorldPosition;
import com.example.mmo.server.event.*;
import java.util.List;
import java.util.concurrent.CompletableFuture;

/** A request carries no origin, region, floor, speed or trusted waypoints. */
public final class MoveRequestedEvent extends AbstractServerEvent {
    private final long id;
    private final WorldPosition destination;
    private final CompletableFuture<World.Result> result = new CompletableFuture<>();

    public MoveRequestedEvent(long id, WorldPosition destination) {
        super(null, 0);
        this.id = id;
        this.destination = java.util.Objects.requireNonNull(destination);
    }

    public CompletableFuture<World.Result> result() { return result.copy(); }

    @Override public List<ServerEvent> ingest(ServerEventContext context) {
        result.complete(context.world().move(id, destination, context.currentTick()));
        return List.of();
    }
}
