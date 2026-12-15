package com.example.mmo.server.event;

import java.util.LinkedList;

public final class ServerEventQueue {
    private final LinkedList<QueuedEvent> events = new LinkedList<>();
    private long nextInsertionOrder;

    public synchronized void enqueue(ServerEvent event) {
        if (event == null) {
            throw new IllegalArgumentException("event is required");
        }
        QueuedEvent queued = new QueuedEvent(event, nextInsertionOrder++);
        int index = 0;
        for (QueuedEvent existing : events) {
            if (comesBefore(queued, existing)) {
                events.add(index, queued);
                return;
            }
            index++;
        }
        events.add(queued);
    }

    public synchronized ServerEvent pollDue(long nowMs) {
        QueuedEvent queued = events.peekFirst();
        if (queued == null) {
            return null;
        }
        long triggerAtMs = queued.event().getTriggerAtMs();
        if (triggerAtMs != 0 && triggerAtMs > nowMs) {
            return null;
        }
        return events.removeFirst().event();
    }

    public synchronized int size() {
        return events.size();
    }

    private boolean comesBefore(QueuedEvent candidate, QueuedEvent existing) {
        long candidateTime = candidate.event().getTriggerAtMs();
        long existingTime = existing.event().getTriggerAtMs();
        if (candidateTime == existingTime) {
            return candidate.insertionOrder() < existing.insertionOrder();
        }
        if (candidateTime == 0) {
            return existingTime != 0;
        }
        if (existingTime == 0) {
            return false;
        }
        return candidateTime < existingTime;
    }

    private record QueuedEvent(ServerEvent event, long insertionOrder) {
    }
}
