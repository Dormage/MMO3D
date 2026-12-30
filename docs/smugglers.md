# Tobin and Qadir

Tobin Reed in Greenmarch sells green spice. Qadir in Ashkari sells white powder.
Each buys what the other one sells. A pouch costs 10 gold and brings 20 in the other
city, as many as the player can pay for and carry. Nothing limits how often.

The walk between them is at least 760 metres one way, through dangerous maps.

| | |
|---|---|
| A player kills the carrier | All goods lie there for the killer, for one minute |
| Anything else kills the carrier | They stay where the carrier fell for an hour, for the carrier only |
| Bank and guild bank | Refuse them |
| Teleporter | Refuses anyone who carries them, except game masters |
| Shops, Black Market, auction house | Do not buy them |
| Player trades | Allowed |

Death sends a hero to the home city. That is why the goods stay behind: otherwise
dying would be the fastest way across.

## Changing it

Prices, reward and `stack`, how many fit into one bag slot, are in `SMUGGLING` in
`scripts/town_goods.gd` and again in `backend_v2/data/inventory.json`. Both must be
the same, so a change needs a new client. With a stack of 1 a full bag of 35 earns
350 gold per walk. With 99 it would be about 35,000.

The rules on death, banks and teleporters belong to the item protection
**Smuggled** (`contraband` in `data/item_rules.json`), which the dashboard can set
for any item.

## For bots

The usual bag requests work within 2.45 metres of the NPC, Tobin with station 1500
and Qadir with 1501. `buy` (7) takes the item key as the offer, `sell` (8) any slot
with the goods. Both may end with the quantity as a 32-bit number; without it, it is
one. A sale takes the rest from other slots. A request is done completely or not at
all.

## Tests

`tests/test_smugglers.gd` offline in either city, `tests/test_smugglers_live.py`
with a server. The icons come from `art/item_icons/contraband.py`.
