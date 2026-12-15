package com.example.mmo.application;

import static com.example.mmo.application.InventoryService.*;
import com.example.mmo.persistence.AuctionRepository;
import com.example.mmo.persistence.AuctionRepository.Order;
import java.sql.SQLException;
import java.util.*;

/** One execution is scoped to one SQL transaction. Resting orders get price/time priority. */
final class Auction {
    record Receipt(int left, long paid) {}
    record Settlement(Map<Integer,Bag> bags, List<Order> changes, Receipt receipt) {}

    private final AuctionRepository.Tx tx;
    private final int actor;
    private final Map<Integer,Bag> bags = new LinkedHashMap<>();
    private final List<Order> changes = new ArrayList<>();
    private long paid;

    Auction(AuctionRepository.Tx tx, int actor) {
        this.tx = tx;
        this.actor = actor;
    }

    private Bag load(int owner) throws SQLException {
        if (bags.containsKey(owner)) return bags.get(owner);
        return JSON.fromJson(tx.inventory(owner),Bag.class);
    }

    Settlement execute(Command c) throws SQLException {
        var bag = load(actor);
        require(bag.rev == c.rev, "Bag changed. Try again.");
        bags.put(actor, bag);
        int left = 0;
        switch (c.action) {
            case "auction_create" -> left = create(bag,c);
            case "auction_cancel" -> {
                var o = tx.find(c.id);
                require(o.owner() == actor, "You can only cancel your own orders.");
                if (o.sell()) store(bag.slots,new Item(o.uid(),o.key(),o.tier(),o.count(),o.definition()),28);
                else bag.gold += (long)o.count()*o.price();
                update(o.remaining(0),true);
            }
            case "auction_fill" -> {
                var maker = tx.find(c.id);
                require(maker.owner() != actor && c.count > 0 && c.count <= maker.count(), "Invalid fill.");
                if (maker.sell()) {
                    long cost = (long)c.count*maker.price();
                    require(bag.gold >= cost, "Not enough gold.");
                    bag.gold -= cost;
                } else consume(bag,maker.key(),maker.tier(),c.count);
                require(match(maker,null,c.count), "The buyer needs more bag space.");
            }
            default -> throw new IllegalArgumentException("Invalid auction command.");
        }
        for (var entry : bags.entrySet()) {
            var next = entry.getValue();
            long previous = next.rev++;
            String encoded = JSON.toJson(next);
            require(encoded.length() <= 60000,"Inventory too large for delivery.");
            tx.save(entry.getKey(),previous,encoded);
        }
        return new Settlement(bags,changes,new Receipt(left,paid));
    }

    private void update(Order o, boolean cancel) throws SQLException {
        tx.update(o,cancel);
        changes.add(o);
    }

    private int create(Bag bag, Command c) throws SQLException {
        require(c.sell != null && c.price > 0 && c.count > 0 && c.count <= limit(c.key),"Invalid order.");
        int def = definition(c.key,c.tier);
        long uid = 0;
        if (c.sell) {
            var item = owned(bag.slots,c);
            require(numbered(c.src,28) && c.key.equals(item.key()) && c.tier == item.tier(),"Invalid sale.");
            take(bag.slots,c.src,c.count);
            uid = item.count() == c.count ? item.uid() : ++bag.serial;
        } else {
            long cost = (long)c.count*c.price;
            require(bag.gold >= cost,"Not enough gold to reserve this bid.");
            bag.gold -= cost;
        }
        var incoming = tx.create(new Order(0,actor,c.key,c.tier,c.sell,c.count,c.price,uid,def));
        int left = c.count;
        for (var maker : tx.matches(incoming)) {
            int n = Math.min(left,maker.count());
            if (!match(maker,incoming,n)) continue;
            left -= n;
            if (left == 0) break;
        }
        update(incoming.remaining(left),false);
        if (left > 0) tx.checkLimit(actor);
        return left;
    }

    private boolean match(Order maker, Order incoming, int n) throws SQLException {
        var other = load(maker.owner());
        var buyer = maker.sell() ? bags.get(actor) : other;
        var seller = maker.sell() ? other : bags.get(actor);
        // Item instance IDs are character-local. Delivery must allocate in the buyer's namespace.
        if (!hasRoom(buyer,maker,n)) {
            if (maker.sell()) throw new IllegalArgumentException("Make room in your bag.");
            return false;
        }
        store(buyer.slots,buyer.mint(maker.key(),maker.tier(),n),28);
        long total = (long)n*maker.price();
        seller.gold += total;
        paid += total;
        if (incoming != null && !incoming.sell()) buyer.gold += (long)n*(incoming.price()-maker.price());
        bags.put(maker.owner(),other);
        tx.fill(maker,incoming == null ? null : incoming.id(),actor,n);
        update(maker.remaining(maker.count()-n),false);
        return true;
    }

    private boolean hasRoom(Bag buyer, Order o, int n) {
        for (int i=0; i<28; i++) {
            var item = buyer.slots.get(""+i);
            if (item == null) return true;
            if (item.key().equals(o.key()) && item.tier() == o.tier()) n -= limit(o.key())-item.count();
        }
        return n <= 0;
    }
}
