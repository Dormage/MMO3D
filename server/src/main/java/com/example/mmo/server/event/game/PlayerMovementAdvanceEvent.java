package com.example.mmo.server.event.game;

import com.example.mmo.server.event.*;
import java.util.*;

final class PlayerMovementAdvanceEvent extends AbstractServerEvent {
    private final long id;

    PlayerMovementAdvanceEvent(UUID parent, long id) {
        super(parent, 0);
        this.id = id;
    }

    @Override public List<ServerEvent> ingest(ServerEventContext context) {
        context.world().advance(id, context.currentTick());
        return List.of();
    }
}
