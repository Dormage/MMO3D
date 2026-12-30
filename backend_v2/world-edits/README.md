The server keeps what the admin panel's world editor saves here, one file per map and layer.
Without a saved NPC layer, First City and Ashkari Bazaar start with their bankers,
auctioneers and nine refining stations. Greenmarch also has Tobin Reed and fourteen bystanders.
Ashkari has Qadir and twelve bystanders. Tollhaven starts with Marra Ninekeys, four guards and
ten bystanders. Other NPCs and all monsters require placement.
Saved NPC layers override these defaults, including intentionally empty layers.
On load the original First City counters and bank guards follow the renovated storefronts.
Custom placements are preserved.

For an existing city, open the world editor, select NPCs, then choose **Add missing city services**.
This adds the missing counters and workshops to the draft at their authored positions.
Review the markers and choose **Save map** to publish, or **Undo** to cancel.

`teleports.json` holds every teleport and where it leads, from the map editor's Teleports layer.
Game updates still bring new teleports and move the ones nobody changed here.


## City contacts

The defaults in `data/city_contacts.json` are shared with the offline client.
In the world editor, select **NPCs**, filter by name, then use **Move** to
drag the marker onto walkable ground. Adjust its rotation and choose **Save map**.

- Tobin Reed (1500) stands by the Greenmarch wheat field at X −9.25, Z 31.25.
- Qadir (1501) sits beside the Ashkari spice stall at X −4.75, Z 12.25.
  Leave space for his rug and shisha, which move and rotate with him.

Both trade smuggled goods, see `docs/smugglers.md`. Deploy the matching client assets with the server.
Clients before build 20 receive neither. Older nonempty layouts gain a
missing contact if the post and ID are free and the NPC is not already placed.
The next save records `cityContacts` so later deletions persist. Empty layouts
stay empty.

## Greenmarch

The town layer reads `data/greenmarch_posts.json`. Look for the teal markers in
**NPCs** or use **Find scenery NPC**. The farmers tend the southern fields and
northern pens. The food sellers and florist are at the eastern well. Cole owns
the anvil, so leave a metre free in front of him. Keep the fiddler and seated
miller within earshot of each other. Each post can be moved or rotated separately.
These figures have no collision or dialogue. Their animations play locally.

A saved layout with the bank or auctioneer gains the new residents at free
posts. The next editor save records `greenmarchStaffed` to preserve deletions.
Empty layouts stay empty. As in Ashkari, scenery requires client build 19 or later.

## Ashkari Bazaar

The desert NPC layer uses `data/bazaar_posts.json` for twelve non-blocking
residents. In **NPCs**, use **Find scenery NPC** to cycle through them or
filter by name. Each marker controls a figure and its props. Salim owns
the tea table. Keep Yasra facing him about 2.5 m away. Use **Preview in 3D**
to check space around the rugs and awnings.

An older saved layer with a bank or auction counter gains the residents at
free posts on load. The first subsequent save records `bazaarStaffed` so
removed figures stay removed. Empty layers stay empty. As in Tollhaven, the
server sends scenery to client builds 19 and later. Animations run locally.

## Tollhaven Black Market

The NPC layer for `ruins2` uses `data/black_market_posts.json` for the default crew.
The world editor can move, rotate or remove each figure separately. Only Marra
(service 101) opens the market. Scenery entries have no collision or quest actions.
Client builds before 19 receive only interactive NPCs.

On first load, existing layers with service 101 gain missing crew at unoccupied
posts. The two personal guards flank the saved dealer where walkable space allows.
Existing IDs, custom placements and layers without a dealer are preserved.
The editor records `marketStaffed` and `marketActivities` on the dealer row. A
staffed market saved before the activity update gains just the new posts.
Further saves preserve deletions.

In the NPC layer, teal markers are scenery. **Find scenery NPC** cycles through
the placed characters matching the filter. Use **Preview in 3D** to check
poses before saving. Rattle owns the dice barrel. Keep Mina opposite him at
about 2.1 m for the game. Cask and Pip carry their own barrel seats. Chart
and Vela face each other over a map. Rookeye and Kel watch the approaches.
Each NPC can move independently. Activity loops are local cosmetic animations.
