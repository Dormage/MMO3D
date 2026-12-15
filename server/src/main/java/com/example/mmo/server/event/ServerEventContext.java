package com.example.mmo.server.event;

import com.example.mmo.game.World;
import java.util.Objects;

/** Tick and clock shared by the root and all its children during ingestion. */
public final class ServerEventContext {
    private final World world;
    private final EventMetricsService metrics;
    private long currentTick;
    private long currentTimeMs;

    public ServerEventContext(World world) {
        this(world, EventMetricsService.disabled());
    }

    public ServerEventContext(World world, EventMetricsService metrics) {
        this.world = Objects.requireNonNull(world);
        this.metrics = Objects.requireNonNull(metrics);
    }

    public void beginTick(long tick, long nowMs) {
        currentTick = tick;
        currentTimeMs = nowMs;
    }

    public long currentTimeMs() { return currentTimeMs; }
    public long currentTick() { return currentTick; }
    public World world() { return world; }
    public EventMetricsService metricsService() { return metrics; }
}
