package com.example.mmo.server.event.game;

import com.example.mmo.server.event.*;
import java.util.*;

public final class MovementTickEvent extends AbstractServerEvent {
    public MovementTickEvent() { super(null, 0); }

    @Override public List<ServerEvent> ingest(ServerEventContext context) {
        List<ServerEvent> children = new ArrayList<>();
        for (long id : context.world().movingPlayers()) {
            children.add(new PlayerMovementAdvanceEvent(getEventId(), id));
        }
        return children;
    }
}
