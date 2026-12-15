package com.example.mmo.server.event;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.LongSupplier;
import java.util.logging.Level;
import java.util.logging.Logger;

/** Collects event-ingestion samples off the game-loop thread and publishes short-lived aggregates. */
public final class EventMetricsService implements AutoCloseable {
    private static final Logger LOGGER = Logger.getLogger(EventMetricsService.class.getName());
    public static final long BUCKET_INTERVAL_MS = 1_000L;
    public static final long RETENTION_MS = 5 * 60 * 1_000L;
    private static final int CONSUMER_BATCH_SIZE = 1_024;
    private static final int DEFAULT_QUEUE_CAPACITY = 8_192;
    private static final EventMetricsService DISABLED = new EventMetricsService(false, 1, System::currentTimeMillis);

    private final ArrayBlockingQueue<MetricSample> samples;
    private final LongSupplier clock;
    private final AtomicLong droppedSamples = new AtomicLong();
    private final AtomicLong consumerFailures = new AtomicLong();
    private final Map<Long, MutableBucket> pendingBuckets = new HashMap<>();
    private final Deque<BucketSnapshot> completedBuckets = new ArrayDeque<>();
    private volatile boolean accepting;
    private volatile boolean running;
    private volatile Thread consumerThread;
    private volatile Map<String, Object> publishedSnapshot = emptySnapshot();
    private volatile String lastConsumerFailure;
    private long processedSamples;
    private volatile long reportedProcessedSamples;
    private volatile long lastProcessedAtMs;
    private volatile long lastPublishedBucketMs;
    private volatile long publishedSnapshotCount;
    private long lastPublishedBoundaryMs = Long.MIN_VALUE;

    public EventMetricsService() {
        this(DEFAULT_QUEUE_CAPACITY);
    }

    public EventMetricsService(int queueCapacity) {
        this(true, queueCapacity, System::currentTimeMillis);
    }

    EventMetricsService(int queueCapacity, LongSupplier clock) {
        this(true, queueCapacity, clock);
    }

    private EventMetricsService(boolean accepting, int queueCapacity, LongSupplier clock) {
        if (queueCapacity <= 0) {
            throw new IllegalArgumentException("queueCapacity must be positive");
        }
        if (clock == null) {
            throw new IllegalArgumentException("clock is required");
        }
        this.accepting = accepting;
        this.samples = new ArrayBlockingQueue<>(queueCapacity);
        this.clock = clock;
    }

    public static EventMetricsService disabled() {
        return DISABLED;
    }

    public synchronized void start() {
        if (!accepting || running) {
            return;
        }
        running = true;
        Thread thread = new Thread(this::consume, "event-metrics");
        thread.setDaemon(true);
        consumerThread = thread;
        thread.start();
    }

    public synchronized void stop() {
        if (!accepting) {
            return;
        }
        running = false;
        accepting = false;
        Thread thread = consumerThread;
        if (thread != null) {
            thread.interrupt();
            try {
                thread.join(2_000L);
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
            }
            consumerThread = null;
        }
        publishIfDue(clock.getAsLong());
    }

    @Override
    public void close() {
        stop();
    }

    public boolean isEnabled() {
        return accepting;
    }

    /** Non-blocking handoff used by the event-ingestion thread. */
    public void report(String eventType, long durationNanos, boolean error, String errorType, long completedAtMs) {
        if (!accepting) {
            return;
        }
        MetricSample sample = new MetricSample(eventType, Math.max(0L, durationNanos), error,
                errorType, completedAtMs);
        if (!samples.offer(sample)) {
            droppedSamples.incrementAndGet();
        }
    }

    public Map<String, Object> snapshot() {
        Map<String, Object> snapshot = new HashMap<>(publishedSnapshot);
        snapshot.put("queue_depth", samples.size());
        snapshot.put("dropped_samples", droppedSamples.get());
        snapshot.put("consumer_running", running && consumerThread != null && consumerThread.isAlive());
        snapshot.put("consumer_failures", consumerFailures.get());
        snapshot.put("last_consumer_failure", lastConsumerFailure);
        snapshot.put("processed_samples", reportedProcessedSamples);
        snapshot.put("last_processed_at_ms", lastProcessedAtMs == 0 ? null : lastProcessedAtMs);
        snapshot.put("last_published_bucket_ms", lastPublishedBucketMs == 0 ? null : lastPublishedBucketMs);
        snapshot.put("published_snapshot_count", publishedSnapshotCount);
        return snapshot;
    }

    void processForTesting(long nowMs) {
        drainBatch(Integer.MAX_VALUE);
        reportedProcessedSamples = processedSamples;
        publishIfDue(nowMs);
    }

    private void consume() {
        while (running) {
            try {
                MetricSample sample = samples.poll(100L, TimeUnit.MILLISECONDS);
                if (sample != null) {
                    addSample(sample);
                    processedSamples++;
                    drainBatch(CONSUMER_BATCH_SIZE - 1);
                    reportedProcessedSamples = processedSamples;
                    lastProcessedAtMs = clock.getAsLong();
                    publishIfDue(lastProcessedAtMs);
                } else {
                    publishIfDue(clock.getAsLong());
                }
            } catch (InterruptedException exception) {
                // An interrupt is also used to wake the consumer during shutdown. If the
                // service is still running, InterruptedException already cleared the flag;
                // continue polling instead of restoring a flag that would make every poll
                // fail immediately.
                if (!running) {
                    break;
                }
                continue;
            } catch (RuntimeException exception) {
                recordConsumerFailure(exception);
            }
        }
        drainBatch(Integer.MAX_VALUE);
        reportedProcessedSamples = processedSamples;
        try {
            publishIfDue(clock.getAsLong());
        } catch (RuntimeException exception) {
            recordConsumerFailure(exception);
        }
    }

    private void drainBatch(int maxSamples) {
        int remaining = maxSamples;
        List<MetricSample> batch = new ArrayList<>(Math.min(CONSUMER_BATCH_SIZE, maxSamples));
        while (remaining > 0) {
            batch.clear();
            samples.drainTo(batch, Math.min(CONSUMER_BATCH_SIZE, remaining));
            if (batch.isEmpty()) {
                return;
            }
            for (MetricSample sample : batch) {
                try {
                    addSample(sample);
                    processedSamples++;
                } catch (RuntimeException exception) {
                    recordConsumerFailure(exception);
                }
            }
            remaining -= batch.size();
        }
    }

    private void recordConsumerFailure(RuntimeException exception) {
        consumerFailures.incrementAndGet();
        lastConsumerFailure = exception.getClass().getSimpleName() + ": " + exception.getMessage();
        LOGGER.log(Level.WARNING, "Event metrics consumer recovered from an aggregation error", exception);
    }

    private void addSample(MetricSample sample) {
        long bucketStart = bucketStart(sample.completedAtMs());
        MutableBucket bucket = pendingBuckets.computeIfAbsent(bucketStart, MutableBucket::new);
        bucket.add(sample);
    }

    private void publishIfDue(long nowMs) {
        long currentBucketStart = bucketStart(nowMs);
        if (currentBucketStart <= lastPublishedBoundaryMs) {
            return;
        }

        List<Long> ready = pendingBuckets.keySet().stream()
                .filter(start -> start < currentBucketStart)
                .sorted()
                .toList();
        for (Long start : ready) {
            MutableBucket bucket = pendingBuckets.remove(start);
            if (bucket != null && start >= nowMs - RETENTION_MS) {
                completedBuckets.addLast(bucket.snapshot());
            }
        }

        long oldestAllowed = currentBucketStart - RETENTION_MS;
        completedBuckets.removeIf(bucket -> bucket.startMs() < oldestAllowed);
        publishedSnapshot = buildSnapshot();
        publishedSnapshotCount++;
        lastPublishedBoundaryMs = currentBucketStart;
        lastPublishedBucketMs = currentBucketStart;
    }

    private Map<String, Object> buildSnapshot() {
        List<Map<String, Object>> buckets = new ArrayList<>();
        for (BucketSnapshot bucket : completedBuckets) {
            buckets.add(bucket.toMap());
        }
        Map<String, Object> result = new HashMap<>();
        result.put("interval_ms", BUCKET_INTERVAL_MS);
        result.put("retention_ms", RETENTION_MS);
        result.put("buckets", Collections.unmodifiableList(buckets));
        return Collections.unmodifiableMap(result);
    }

    private static Map<String, Object> emptySnapshot() {
        Map<String, Object> result = new HashMap<>();
        result.put("interval_ms", BUCKET_INTERVAL_MS);
        result.put("retention_ms", RETENTION_MS);
        result.put("buckets", List.of());
        return Collections.unmodifiableMap(result);
    }

    private static long bucketStart(long timestampMs) {
        return Math.floorDiv(timestampMs, BUCKET_INTERVAL_MS) * BUCKET_INTERVAL_MS;
    }

    private record MetricSample(String eventType, long durationNanos, boolean error,
                                String errorType, long completedAtMs) {
    }

    private static final class MutableBucket {
        private final long startMs;
        private final MutableStats overall = new MutableStats();
        private final Map<String, MutableStats> byEventType = new HashMap<>();

        private MutableBucket(long startMs) {
            this.startMs = startMs;
        }

        private void add(MetricSample sample) {
            overall.add(sample);
            byEventType.computeIfAbsent(sample.eventType(), ignored -> new MutableStats()).add(sample);
        }

        private BucketSnapshot snapshot() {
            Map<String, StatsSnapshot> stats = new TreeMap<>();
            byEventType.forEach((eventType, value) -> stats.put(eventType, value.snapshot()));
            return new BucketSnapshot(startMs, overall.snapshot(), stats);
        }
    }

    private static final class MutableStats {
        private long count;
        private long totalDurationNanos;
        private long minDurationNanos = Long.MAX_VALUE;
        private long maxDurationNanos;
        private long errorCount;
        private final Map<String, Long> errorTypes = new HashMap<>();

        private void add(MetricSample sample) {
            count++;
            totalDurationNanos += sample.durationNanos();
            minDurationNanos = Math.min(minDurationNanos, sample.durationNanos());
            maxDurationNanos = Math.max(maxDurationNanos, sample.durationNanos());
            if (sample.error()) {
                errorCount++;
                if (sample.errorType() != null) {
                    errorTypes.merge(sample.errorType(), 1L, Long::sum);
                }
            }
        }

        private StatsSnapshot snapshot() {
            long min = count == 0 ? 0L : minDurationNanos;
            return new StatsSnapshot(count, totalDurationNanos, min, maxDurationNanos,
                    errorCount, new TreeMap<>(errorTypes));
        }
    }

    private record StatsSnapshot(long count, long totalDurationNanos, long minDurationNanos,
                                 long maxDurationNanos, long errorCount,
                                 Map<String, Long> errorTypes) {
        private Map<String, Object> toMap() {
            Map<String, Object> result = new HashMap<>();
            result.put("count", count);
            result.put("total_duration_ms", nanosToMillis(totalDurationNanos));
            result.put("average_duration_ms", averageDurationMs());
            result.put("min_duration_ms", nanosToMillis(minDurationNanos));
            result.put("max_duration_ms", nanosToMillis(maxDurationNanos));
            result.put("error_count", errorCount);
            result.put("error_rate", count == 0 ? 0.0 : (double) errorCount / count);
            result.put("error_types", errorTypes);
            return result;
        }

        private double averageDurationMs() {
            return count == 0 ? 0.0 : nanosToMillis((double) totalDurationNanos / count);
        }
    }

    private record BucketSnapshot(long startMs, StatsSnapshot overall,
                                  Map<String, StatsSnapshot> byEventType) {
        private Map<String, Object> toMap() {
            Map<String, Object> result = new HashMap<>();
            result.put("start_ms", startMs);
            result.putAll(overall.toMap());
            Map<String, Object> eventTypes = new TreeMap<>();
            byEventType.forEach((eventType, stats) -> eventTypes.put(eventType, stats.toMap()));
            result.put("event_types", eventTypes);
            return result;
        }
    }

    private static double nanosToMillis(long nanos) {
        return nanos / 1_000_000.0;
    }

    private static double nanosToMillis(double nanos) {
        return nanos / 1_000_000.0;
    }
}
