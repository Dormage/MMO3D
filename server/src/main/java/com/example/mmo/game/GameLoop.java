package com.example.mmo.game;

import com.example.mmo.server.event.AbstractServerEvent;
import com.example.mmo.server.event.ServerEvent;
import com.example.mmo.server.event.ServerEventContext;
import com.example.mmo.server.event.ServerEventProcessor;
import com.example.mmo.server.event.ServerEventQueue;
import com.example.mmo.server.event.game.MovementTickEvent;

import java.util.List;
import java.util.UUID;
import java.util.function.Supplier;

public final class GameLoop {
    public static final int TICKS_PER_SECOND = GameTiming.SERVER_TPS;
    public static final long TICK_MS = GameTiming.TICK_MS;
    private static final long TICK_NANOS = TICK_MS * 1_000_000L;
    private static final int MAX_CATCH_UP_TICKS = 5;

    private final ServerEventQueue eventQueue;
    private final ServerEventProcessor eventProcessor;
    private final java.util.List<Supplier<ServerEvent>> tickEventSuppliers = new java.util.ArrayList<>();
    private Thread thread;
    private boolean running;
    private long tickCount;

    public GameLoop(ServerEventContext context) {
        this.eventQueue = new ServerEventQueue();
        this.eventProcessor = new ServerEventProcessor(eventQueue, context);
    }

    public void addTickListener(TickListener listener) {
        if (listener != null) {
            tickEventSuppliers.add(() -> new TickListenerEvent(null, 0, listener, getTickCount() + 1));
        }
    }

    public void addTickEventSupplier(Supplier<ServerEvent> supplier) {
        if (supplier != null) {
            tickEventSuppliers.add(supplier);
        }
    }

    public synchronized void start() {
        if (running || (thread != null && thread.isAlive())) {
            return;
        }
        running = true;
        thread = new Thread(this::runLoop, "game-loop");
        thread.start();
    }

    public void stop() {
        Thread threadToJoin;
        synchronized (this) {
            if (!running) {
                return;
            }
            running = false;
            threadToJoin = thread;
        }

        if (threadToJoin != null && threadToJoin != Thread.currentThread()) {
            threadToJoin.interrupt();
            try {
                threadToJoin.join();
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
            }
        }
    }

    public void enqueueCommand(Runnable command) {
        if (command == null) {
            throw new IllegalArgumentException("command is required");
        }
        eventQueue.enqueue(new RunnableCommandEvent(null, 0, command));
    }

    public void enqueueEvent(ServerEvent event) {
        eventQueue.enqueue(event);
    }

    public synchronized void tick() {
        tick(System.currentTimeMillis());
    }

    /** Explicit time for deterministic offline simulation. */
    public synchronized void tick(long nowMs) {
        if (running && Thread.currentThread() != thread) {
            throw new IllegalStateException("Only the game loop can advance a live world");
        }
        long currentTick = tickCount;
        eventQueue.enqueue(new MovementTickEvent());
        for (Supplier<ServerEvent> supplier : tickEventSuppliers) {
            ServerEvent event = supplier.get();
            if (event != null) {
                eventQueue.enqueue(event);
            }
        }
        eventProcessor.context().beginTick(currentTick, nowMs);
        eventProcessor.drainDueEvents(nowMs);
        tickCount++;
    }

    public synchronized long getTickCount() {
        return tickCount;
    }

    public synchronized boolean isRunning() {
        return running;
    }

    private void runLoop() {
        long nextTickAt = System.nanoTime();
        while (isRunning()) {
            long now = System.nanoTime();
            if (now < nextTickAt) {
                sleepNanos(nextTickAt - now);
                continue;
            }

            int catchUpTicks = 0;
            do {
                tick();
                nextTickAt += TICK_NANOS;
                catchUpTicks++;
                now = System.nanoTime();
            } while (isRunning() && now >= nextTickAt && catchUpTicks < MAX_CATCH_UP_TICKS);

            if (catchUpTicks == MAX_CATCH_UP_TICKS && now >= nextTickAt) {
                nextTickAt = now + TICK_NANOS;
            }
        }
    }

    private void sleepNanos(long nanos) {
        if (nanos <= 0) {
            return;
        }

        try {
            long millis = nanos / 1_000_000L;
            int remainderNanos = (int) (nanos % 1_000_000L);
            Thread.sleep(millis, remainderNanos);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
        }
    }

    private static final class RunnableCommandEvent extends AbstractServerEvent {
        private final Runnable command;

        private RunnableCommandEvent(UUID parentEventId, long triggerAtMs, Runnable command) {
            super(parentEventId, triggerAtMs);
            this.command = command;
        }

        @Override
        public List<ServerEvent> ingest(ServerEventContext context) {
            command.run();
            return List.of();
        }
    }

    private static final class TickListenerEvent extends AbstractServerEvent {
        private final TickListener listener;
        private final long tickCount;

        private TickListenerEvent(UUID parentEventId, long triggerAtMs, TickListener listener, long tickCount) {
            super(parentEventId, triggerAtMs);
            this.listener = listener;
            this.tickCount = tickCount;
        }

        @Override
        public List<ServerEvent> ingest(ServerEventContext context) {
            listener.onTick(tickCount);
            return List.of();
        }
    }
}
