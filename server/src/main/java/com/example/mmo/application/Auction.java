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
            case "auction_edit" -> left = replace(bag,c);
            case "auction_create" -> left = create(bag,c);
            case "auction_cancel" -> {
                var o = tx.find(c.id);
                require(o.owner() == actor, "You can only cancel your own orders.");
                if (o.sell()) store(bag.slots,new Item(o.uid(),o.key(),o.tier(),o.count(),o.definition(),o.instanceId(),o.craftedBy()),BAG);
                else bag.gold += (long)o.count()*o.price();
                update(o.remaining(0),true);
            }
            case "auction_fill" -> {
                var maker = tx.find(c.id);
                require(maker.owner() != actor && c.count > 0 && c.count <= maker.count(), "Invalid fill.");
                Item offered = null;
                if (maker.sell()) {
                    long cost = (long)c.count*maker.price();
                    require(bag.gold >= cost, "Not enough gold.");
                    bag.gold -= cost;
                } else offered = consume(bag,maker.key(),maker.tier(),c.count,false);
                require(match(maker,null,c.count,offered), "The buyer needs more bag space.");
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
        require(!"venom_extractor".equals(c.key), "Quest equipment cannot be traded.");
        require(c.sell != null && c.price > 0 && c.count > 0 && c.count <= limit(c.key),"Invalid order.");
        int def = definition(c.key,c.tier);
        long uid = 0;
        Item item = null;
        if (c.sell) {
            item = owned(bag.slots,c);
            require(numbered(c.src,BAG) && c.key.equals(item.key()) && c.tier == item.tier(),"Invalid sale.");
            take(bag.slots,c.src,c.count);
            uid = item.count() == c.count ? item.uid() : ++bag.serial;
        } else {
            long cost = (long)c.count*c.price;
            require(bag.gold >= cost,"Not enough gold to reserve this bid.");
            bag.gold -= cost;
        }
        return place(new Order(0,actor,c.key,c.tier,c.sell,c.count,c.price,uid,def,
                item==null ? null : item.instanceId(),item==null ? null : item.craftedBy()),item);
    }

    // Replace only the unfilled balance. A new ID gives the replacement fresh time priority.
    private int replace(Bag bag, Command c) throws SQLException {
        var old = tx.find(c.id);
        require(old.owner()==actor, "You can only edit your own orders.");
        require(c.price>0 && c.count>0 && c.count<=limit(old.key()), "Invalid order.");
        require(old.count()!=c.count || old.price()!=c.price, "Change the price or quantity.");
        Item item = null;
        if (old.sell()) {
            int delta = c.count-old.count();
            if (delta>0) consume(bag,old.key(),old.tier(),delta);
            if (delta<0) store(bag.slots,bag.mint(old.key(),old.tier(),-delta),BAG);
            item = new Item(old.uid(),old.key(),old.tier(),c.count,old.definition(),old.instanceId(),old.craftedBy());
        } else {
            long delta = (long)c.count*c.price-(long)old.count()*old.price();
            require(bag.gold>=delta,"Not enough gold to reserve this bid.");
            bag.gold-=delta;
        }
        update(old.remaining(0),true);
        return place(new Order(0,actor,old.key(),old.tier(),old.sell(),c.count,c.price,old.uid(),
                old.definition(),old.instanceId(),old.craftedBy()),item);
    }

    private int place(Order order, Item item) throws SQLException {
        var incoming = tx.create(order);
        int left = order.count();
        for (var maker : tx.matches(incoming)) {
            int n = Math.min(left,maker.count());
            if (!match(maker,incoming,n,item)) continue;
            left -= n;
            if (left == 0) break;
        }
        update(incoming.remaining(left),false);
        if (left > 0) tx.checkLimit(actor);
        return left;
    }

    private boolean match(Order maker, Order incoming, int n, Item offered) throws SQLException {
        var other = load(maker.owner());
        var buyer = maker.sell() ? bags.get(actor) : other;
        var seller = maker.sell() ? other : bags.get(actor);
        // The bag UID is local to the buyer. Preserve the crafted instance across delivery.
        if (!hasRoom(buyer,maker,n)) {
            if (maker.sell()) throw new IllegalArgumentException("Make room in your bag.");
            return false;
        }
        String uuid = maker.sell() ? maker.instanceId() : offered.instanceId();
        String creator = maker.sell() ? maker.craftedBy() : offered.craftedBy();
        if (uuid!=null) tx.transfer(uuid,maker.sell()?maker.owner():actor,maker.sell()?actor:maker.owner());
        var delivered = buyer.mint(maker.key(),maker.tier(),n);
        store(buyer.slots,new Item(delivered.uid(),delivered.key(),delivered.tier(),n,
                delivered.definition(),uuid,creator),BAG);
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
        for (int i=0; i<BAG; i++) {
            var item = buyer.slots.get(""+i);
            if (item == null) return true;
            if (item.key().equals(o.key()) && item.tier() == o.tier()) n -= limit(o.key())-item.count();
        }
        return n <= 0;
    }
}
