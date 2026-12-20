package com.example.mmo.server.event.game;

import com.example.mmo.application.QuestService;
import com.example.mmo.server.event.*;
import java.util.List;
import java.util.UUID;

/** Authoritative gameplay or another quest advances matching active objectives. */
public final class QuestProgressEvent extends AbstractServerEvent {
    private final QuestService quests;
    private final QuestService.Cause cause;
    private final String target;
    private final Integer tier;
    private int quantity = 1;

    public static QuestProgressEvent gathered(QuestService quests, String resource, int amount) {
        var event = new QuestProgressEvent(quests, QuestService.Cause.GATHER, resource, 1);
        event.quantity = amount;
        return event;
    }

    public QuestProgressEvent(QuestService quests, QuestService.Cause cause, String target, Integer tier) {
        this(quests, cause, target, tier, null);
    }

    public QuestProgressEvent(QuestService quests, QuestService.Cause cause, String target, Integer tier, UUID parent) {
        super(parent, 0);
        this.quests = quests;
        this.cause = cause;
        this.target = target;
        this.tier = tier;
    }

    @Override public List<ServerEvent> ingest(ServerEventContext context) {
        quests.progress(cause, target, tier, quantity);
        return List.of();
    }
}
