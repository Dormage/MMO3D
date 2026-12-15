package com.example.mmo.server.event;

import java.util.List;
import java.util.UUID;

public abstract class AbstractServerEvent implements ServerEvent {
    private final UUID eventId;
    private final UUID parentEventId;
    private final long triggerAtMs;
    private EventMetricsService metricsService = EventMetricsService.disabled();
    private long metricsStartNanos;
    private boolean metricsEnabled;

    protected AbstractServerEvent(UUID parentEventId, long triggerAtMs) {
        this.eventId = UUID.randomUUID();
        this.parentEventId = parentEventId;
        this.triggerAtMs = triggerAtMs;
    }

    @Override
    public UUID getEventId() {
        return eventId;
    }

    @Override
    public UUID getParentEventId() {
        return parentEventId;
    }

    @Override
    public long getTriggerAtMs() {
        return triggerAtMs;
    }

    @Override
    public List<ServerEvent> trigger(ServerEventContext context) {
        collectMetrics(context);
        Throwable failure = null;
        try {
            return ingest(context);
        } catch (RuntimeException | Error exception) {
            failure = exception;
            throw exception;
        } finally {
            reportMetrics(failure);
        }
    }

    private void collectMetrics(ServerEventContext context) {
        metricsService = context != null ? context.metricsService() : EventMetricsService.disabled();
        metricsEnabled = metricsService.isEnabled();
        if (metricsEnabled) {
            metricsStartNanos = System.nanoTime();
        }
    }

    private void reportMetrics(Throwable failure) {
        if (!metricsEnabled) {
            return;
        }
        metricsService.report(getClass().getSimpleName(), System.nanoTime() - metricsStartNanos,
                failure != null, failure != null ? failure.getClass().getSimpleName() : null,
                System.currentTimeMillis());
    }
}
