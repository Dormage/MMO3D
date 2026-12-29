The server keeps what the admin panel's world editor saves here, one file per map and layer.
Without a saved NPC layer, First City and Ashkari Bazaar start with their bankers,
auctioneers and nine refining stations. Other NPCs and all monsters require placement.
Saved NPC layers override these defaults, including intentionally empty layers.
On load the original First City counters and bank guards follow the renovated storefronts.
Custom placements are preserved.

For an existing city, open the world editor, select NPCs, then choose **Add missing city services**.
This adds the missing counters and workshops to the draft at their authored positions.
Review the markers and choose **Save map** to publish, or **Undo** to cancel.

`teleports.json` holds every teleport and where it leads, from the map editor's Teleports layer.
Game updates still bring new teleports and move the ones nobody changed here.
