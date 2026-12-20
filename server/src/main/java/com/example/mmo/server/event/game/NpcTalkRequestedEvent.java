package com.example.mmo.server.event.game;

import com.example.mmo.application.QuestService;
import com.example.mmo.server.event.*;
import java.util.List;

/** Opening an NPC is the only input needed for talk and deliver objectives. */
public final class NpcTalkRequestedEvent extends AbstractServerEvent {
    private final QuestService quests;
    private final int npc;

    public NpcTalkRequestedEvent(QuestService quests, int npc) {
        super(null, 0);
        this.quests = quests;
        this.npc = npc;
    }

    @Override public List<ServerEvent> ingest(ServerEventContext context) {
        return List.of(new QuestProgressEvent(quests, QuestService.Cause.TALK, Integer.toString(npc), null, getEventId()));
    }
}
