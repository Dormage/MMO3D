package com.example.mmo.server.event;

import java.util.List;
import java.util.UUID;

public interface ServerEvent {
    UUID getEventId();

    UUID getParentEventId();

    long getTriggerAtMs();

    List<ServerEvent> ingest(ServerEventContext context);
    List<ServerEvent> trigger(ServerEventContext context);
}
