# Players page

The dashboard's Players page lists every character, bots included, and shows
one of them in the game's inventory window. A bot appears after it has joined
once.

## Inventory

- Click an empty slot to add an item. Equipment slots only offer what fits.
- Right-click an item to put it on or take it off. Drag it to move it.
- Click an item to remove it, all or part of a stack, or to move it between
  bag and bank. A removed item cannot be brought back.
- It works online and offline, also during a fight.
- Gear added to a taken equipment slot sends the old piece to the bag.
- A character always holds a weapon. Removing it puts back the plain sword,
  which itself cannot be removed.

The figure is a fixed picture. It does not show the worn gear.

## What they do

The list and the sheet show what an online character is doing. Bots report
their own plan. For players the server works it out: walking, fighting and
whom, chopping, mining, in the arena, dead. The sheet also has recent actions,
gold changes, open auction orders and quests. Admin changes are in the action
log as `admin_give_item`, `admin_remove_item`, `admin_move_item` and
`admin_rename`.

## Names

There are two names. The character name is above the head and on
crafted items. The account name is in chat and whispers, and it is the sign-in name. An
insulting student may need both changed, and has to be told the new account
name.

A rename applies at once and also changes the name on items they crafted. Old
chat lines keep the old name. The old and new names are in the action log. A
bot has one name for both; it leaves and rejoins under the new one.

## API

- `POST /api/edit-bag`: `characterId` and `action`
  - `add`: `bank`, `slot`, `key`, `tier`, `count`. An empty slot is the first free one.
  - `remove`: `bank`, `slot`, `uid`, `count`
  - `move`: `bank`, `slot`, `uid`, `toBank`, `to`. An empty `to` puts on or takes off.
- `POST /api/rename`: `characterId`, `name`, `username`

Code: `src/admin/players.rs`, `src/storage/rename.rs`, `Bag::admin_edit`,
`admin/players.js`.
