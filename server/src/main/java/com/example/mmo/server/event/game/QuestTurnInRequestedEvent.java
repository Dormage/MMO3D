package com.example.mmo.server.event.game;

import com.example.mmo.application.QuestService;
import com.example.mmo.server.event.*;
import java.util.List;

public final class QuestTurnInRequestedEvent extends AbstractServerEvent {
    private final QuestService quests;
    private final String quest;
    private final int npc;

    public QuestTurnInRequestedEvent(QuestService quests, String quest, int npc) {
        super(null, 0);
        this.quests = quests;
        this.quest = quest;
        this.npc = npc;
    }

    @Override public List<ServerEvent> ingest(ServerEventContext context) {
        var error = quests.complete(quest, npc);
        if (error != null) {
            quests.reject(error);
            return List.of();
        }
        // A completed quest is an input to quest objectives in other active quests.
        return List.of(new QuestProgressEvent(quests, QuestService.Cause.QUEST, quest, null, getEventId()));
    }
}
