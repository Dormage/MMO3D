package com.example.mmo.server.event;

import java.util.List;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class ServerEventProcessor {
    private static final Logger LOGGER = Logger.getLogger(ServerEventProcessor.class.getName());

    private final ServerEventQueue queue;
    private final ServerEventContext context;

    public ServerEventProcessor(ServerEventQueue queue, ServerEventContext context) {
        if (queue == null) {
            throw new IllegalArgumentException("queue is required");
        }
        if (context == null) {
            throw new IllegalArgumentException("context is required");
        }
        this.queue = queue;
        this.context = context;
    }

    public ServerEventContext context() {
        return context;
    }

    public void drainDueEvents(long nowMs) {
        while (true) {
            ServerEvent event = queue.pollDue(nowMs);
            if (event == null) {
                return;
            }
            try {
                List<ServerEvent> followups = event.trigger(context);
                if (followups != null) {
                    for (ServerEvent followup : followups) {
                        queue.enqueue(followup);
                    }
                }
            } catch (Exception exception) {
                LOGGER.log(Level.SEVERE, "Server event failed: eventId=" + event.getEventId()
                        + " parentEventId=" + event.getParentEventId()
                        + " type=" + event.getClass().getSimpleName(), exception);
            }
        }
    }
}
