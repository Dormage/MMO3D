package com.example.mmo.application;

import com.example.mmo.game.World;
import com.example.mmo.persistence.PlayerStore;

/** Run the same kill and private ground-drop flow that Battle uses. */
public final class MarketEncounter {
    public static void kill(PlayerStore db,World world,int id,String species) throws Exception {
        var p=world.snapshot(id).position();
        new InventoryService(id,world,db).defeat(species,p,p);
    }
}
