# Black Market

The dealer in Tollhaven buys any amount of every piece of gear. Nobody sets the
prices by hand: they follow supply and demand. What it buys ends up in treasure
chests.

**Offer = material cost × start × demand × purse**

| Part | What it does |
| --- | --- |
| Material cost | What the recipe takes, at the prices in `data/black_market.json` |
| Start | 1.5. The first offer for every item |
| Demand | Starts at 100%. Grows 15% a day while nobody sells the item, and falls with every sale |
| Purse | All offers together go up to 150% when the purse is full and down to nothing when it is empty |

An offer never goes below 0.4 or above 8 times the materials, apart from the purse
and the short drop after a sale.

## Demand

Every item of every tier has its own. A sale does two things:

- The next offer drops by 10%, and half of that comes back in 12 hours. Ten equal
  swords in a row bring little, ten different pieces bring nearly full price.
- The level drops for good, until time raises it again. With 30 players a price
  holds at 4 sales a day for tier 1, then 3, 2, 1, one every 2 days, and one every
  4 days for tier 6.

These numbers grow and shrink with the number of players. With 3 players a tenth
of the sales holds the price, with 300 it takes ten times as many. Fewer than 3
count as 3. One sale never takes more than 30% off. Stock that no chest has handed out yet slows the rise.

## Purse

The purse earns 3,000 gold per hour somebody plays, and pays for everything the
dealer buys. That is about what it takes to buy all the gear that can be made from
an hour of gathering, at the first offers. It limits how much gold the Black
Market can bring into the game, however many play and however good they are.

An hour played is 60 logs, ore or essences gathered. Being online does not count,
so idle accounts earn nothing. The number of players is an average of the last
half day or so. A full purse is what the players earn it in a day, and never less
than what 15 players would. More players make it bigger, not emptier.

The dashboard can make the purse endless. The dealer then pays as if it were full,
and only the demand for each item lowers a price. The market stays in balance:
making the same few items still brings next to nothing. But nothing limits the
gold it creates. In the simulation that is about 5,600 gold per hour played instead
of 3,000, and nearly 9,000 with two players. The gold in the purse waits until the
purse is limited again.

## Materials

The dealer does not buy materials. What they are worth is up to the players on the
auction house.

## Quest rewards

A quest can pay out gear from the stash, like a chest does. The first quest gives a
tier 1 weapon and one random tier 3 or 4 piece. If the stash has none of that tier,
the player gets the best lower one, and if it has no weapon at all, a plain sword,
pickaxe or axe. Only one character per account gets it, and for the others the quest
counts as done. The Quests page of the dashboard sets these rewards.

## In the dashboard

The Black Market page shows the purse, the counted players, the last day's
payouts and a chart of each.

| To | Change |
| --- | --- |
| Bring less or more gold into the game | Gold earned per hour played. Works within a day or two |
| Lower or raise all prices at once | Gold in the purse now |
| Let prices take more sales, or fewer | Demand for everything |
| Change one type and tier | Prices by type and tier |
| Remove the limit on gold | Make the purse endless |

Saved settings stay in the database and replace those of the file.

## Trades

The price a player sees stays valid while they think: time never lowers an offer,
only sales do. If somebody else sells first, the sale is refused and the new price
shown.

`backend_v2/src/storage/elastic.rs` holds the arithmetic. Its tests play a month
with 2 to 400 players. Offline, the dealer starts at the first offer and pays a
tenth less for each further piece of a kind.
