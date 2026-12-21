extends "res://scripts/rpg_dialog.gd"
signal travel_requested(destination: String)
signal smith_requested
signal bank_requested
signal auction_requested(mode: String)
const Quests := preload("res://scripts/quests.gd")
var quest_revision := -1
const Goods := preload("res://scripts/town_goods.gd")
var client: Node
var station: int
var page := ""
var intents := {}
var pending := {}
var notice := ""
var receipt := ""
var details := {}

func _ready() -> void:
	super()
	chosen.connect(_choice)

func start(id: int) -> void:
	station = id
	notice = ""
	_home()

func _home() -> void:
	page = "home"
	if station == Goods.SMITH:
		page = "blacksmith_shop"
		present("Blacksmith","Welcome to my shop. Need a weapon?",[
			{"id":"shop","text":"Show me your goods."},{"id":"browse","text":"Browse Auction House"},{"id":"leave","text":"Not today."}])
	elif station == Goods.PORTAL:
		var here := RegionState.current_id()
		var home := here == "town"
		page = "teleporter_menu" if home else "return_to_town"
		var choices := []
		var has_boss_route := false
		for region in RegionState.regions:
			if (region.id == "town") != home:
				# Review-only inspection maps launch from the command line; they
				# must not leak into the player-facing teleporter list.
				if region.get("review", false):
					continue
				if client.remote and region.get("online", true) == false:
					continue
				var label := String(region.name)
				if region.get("boss", false):
					label += " (Final Boss)"
					has_boss_route = true
				choices.append({"id":"travel/"+region.id,"text":label})
		choices.append({"id":"leave","text":"Stay here"})
		var prompt := "Where would you like to go?" if home else "Return to First City?"
		if not client.ground.is_empty():
			prompt += "\nDrops stay here until they expire." if client.remote else "\nUncollected drops disappear when you leave."
		if home and has_boss_route:
			prompt += "\n\nThe Black Dragon’s ward requires 10 living attackers. Once the fight begins, even the portal room is dangerous." if client.remote else "\n\nVisit the Black Dragon Lair online to fight the final boss."
		if here in ["dragon_lair", "dragon_lair_review"]:
			prompt = "The portal hums with cold light. Return to First City?"
		var speaker := "Teleporter" if home else "Fairy Brenda"
		if here in ["dragon_lair", "dragon_lair_review"]:
			speaker = "Obsidian Portal"
		present(speaker,prompt,choices)
	elif station == Goods.GUIDE:
		page = "newbie_guide_intro"
		present("Newbie Guide","Welcome to the world, adventurer! I see you are new here.",[
			{"id":"newbie_guide_page_2","text":"Tell me more about this place."},{"id":"leave","text":"Goodbye."}])
	elif station == Goods.HUNTER:
		if client.remote:
			present("Hunter","I have no work for you right now.",[{"id":"leave","text":"Farewell."}])
		else:
			_hunter()
	elif station == Goods.AUCTIONEER:
		present("Auction House","What would you like to do?",[
			{"id":"submit","text":"Submit a listing"},{"id":"browse","text":"Browse listings"},
			{"id":"orders","text":"My orders"},{"id":"leave","text":"Leave"}])
	elif station == Goods.BANKER:
		present("Banker","Welcome. What would you like to do?",[
			{"id":"open_bank","text":"Open Bank"},{"id":"leave","text":"Walk away"}])
	elif station == Goods.MARKET:
		var camp := RegionState.current_id() == "ruins2"
		if camp:
			present("Black Market","I buy weapons, armor and accessories. Keep your materials for crafting.",[
				{"id":"sell","text":"Sell gear"},{"id":"leave","text":"Leave"}])
			return
		present("Town Trader","Buying or selling, traveler?"+"\nYour purse holds %d gold." % client.snapshot.gold,[
			{"id":"buy","text":"Browse wares"},{"id":"sell","text":"Sell items"},{"id":"leave","text":"Leave"}])
	else:
		present("Crafting Bench","An open pattern book rests beside the vise. Choose a pattern or refine spare parts into new materials.",[
			{"id":"craft","text":"Craft equipment"},{"id":"refine","text":"Refine materials"},{"id":"leave","text":"Leave"}])

func _title(item: Dictionary) -> String:
	var name_text: String = client.catalog.row(item).name
	return name_text if client.catalog.rows[item.key].slot == "" else "T%d  %s" % [item.tier,name_text]

const GRADES := ["Common","Uncommon","Rare","Epic","Legendary","Primordial"]
var craft_tier := 1
var craft_group := ""

func _grades() -> void:
	var choices := []
	for i in GRADES.size():
		var grade := i+1
		var names := PackedStringArray()
		for station_data in [Goods.SAWMILL,Goods.FURNACE,Goods.ESSENCE]:
			names.append(client.catalog.rows[station_data.outputs[i]].tiers[str(grade)].name)
		choices.append({"id":"grade/"+str(grade),"text":"T%d  %s\n        %s" % [grade,GRADES[i]," · ".join(names)]})
	choices.append({"id":"back","text":"Back to the bench"})
	present("Choose a crafting tier","Bring refined wood, metal and knowledge of the same grade. Primordial weapons also need a boss catalyst.",choices,720)

func _patterns() -> void:
	var groups := {}
	for offer in Goods.RECIPES.values():
		if offer.tier != craft_tier:
			continue
		if not groups.has(offer.group):
			groups[offer.group] = {"id":"patterns/"+offer.group,"icon":client.catalog.icon(offer),"item":offer,"ready":0,"total":0}
		var row: Dictionary = groups[offer.group]
		row.total += 1
		if offer.cost.keys().all(func(k): return Goods.count(client.snapshot.slots,k) >= offer.cost[k]):
			row.ready += 1
		row.text = "%s    ·    %d / %d ready" % [offer.group,row.ready,row.total]
	var choices := groups.values()
	choices.append({"id":"craft","text":"Change tier"})
	choices.append({"id":"back","text":"Back to the bench"})
	present("T%d  %s patterns" % [craft_tier,GRADES[craft_tier-1]],"Choose a family to see its recipes.",choices,600)

func _list() -> void:
	var entries := []
	var state: Dictionary = client.snapshot
	intents.clear()
	details.clear()
	var titles := {"buy":"Browse wares","sell":"Sell items","craft":"Craft equipment","refine":"Refine materials"}
	var info := "Your purse holds %d gold." % state.gold
	if page == "sell":
		info += "  Choose one item to sell."
		var sources := []
		for index in preload("res://scripts/item_catalog.gd").CAPACITY:
			var src := str(index)
			if not state.slots.has(src):
				continue
			# Put stackable supplies first so a new character can fund a purchase.
			if client.catalog.rows[state.slots[src].key].slot == "":
				sources.push_front(src)
			else:
				sources.append(src)
		for src in sources:
			var item: Dictionary = state.slots[src]
			var qty := "  ×%d" % item.count if item.count > 1 else ""
			var price: int = Goods.value(item) if client.remote else client.local.local_offer(item)
			var market: bool = client.remote != null and RegionState.current_id() == "ruins2" and item.has("instanceId")
			if market:
				price = int(state.get("marketQuotes", {}).get(src, 0))
				if price <= 0:
					continue
			intents[src] = client.item_intent(src).merged({"action":page,"station":station})
			if market:
				intents[src].price = price
			details[src] = {"title":_title(item),"cost":"%d gold" % price,"item":item}
			entries.append({"item":item,"icon":client.catalog.icon(item),"id":src,"text":"%s%s   ·   %d gold each" % [_title(item),qty,price]})
		if entries.is_empty():
			info = "Your bag is empty. Equipped items stay with you."
	else:
		var list: Dictionary = {"buy":Goods.STOCK,"craft":Goods.RECIPES,"refine":Goods.REFINE}[page]
		if page != "buy":
			info = "Materials shown as owned / required."
		for key in list:
			var offer: Dictionary = list[key]
			if page == "craft" and (offer.tier != craft_tier or offer.group != craft_group):
				continue
			var cost := PackedStringArray()
			var available := true
			if page == "buy":
				cost.append("%d gold" % offer.price)
				available = state.gold >= offer.price
			else:
				for part in offer.cost:
					var held := Goods.count(state.slots,part)
					cost.append("%s %d/%d" % [client.catalog.rows[part].tiers[str(Goods.grade(part))].name,held,offer.cost[part]])
					available = available and held >= offer.cost[part]
			intents[key] = {"action":page,"station":station,"offer":key,"rev":state.rev}
			details[key] = {"title":_title(offer),"cost":", ".join(cost),"item":offer}
			var separator := "   ·   " if page == "buy" else "\n        "
			entries.append({"item":offer,"icon":client.catalog.icon(offer),"id":key,"text":_title(offer)+separator+", ".join(cost),"disabled":not available})
	if page == "craft":
		titles.craft = "T%d  %s" % [craft_tier,craft_group]
		if craft_tier == 6:
			info += {"Blades":"  Crystal from Prismarch.","Heavy weapons":"  Crystal from Prismarch or scale from Azure Dragon.","Bows & staves":"  Scale from Azure Dragon or thread from Eclipse Seraph."}.get(craft_group,"")
		entries.append({"id":"grade/"+str(craft_tier),"text":"Other patterns"})
	entries.append({"id":"back","text":"Back"})
	present(titles[page],notice+info,entries,665)
	notice = ""

func _choice(id: String) -> void:
	if id == "craft":
		_grades()
		return
	if id.begins_with("grade/"):
		craft_tier = int(id.trim_prefix("grade/"))
		_patterns()
		return
	if id.begins_with("patterns/"):
		craft_group = id.trim_prefix("patterns/")
		page = "craft"
		_list()
		return
	if id.begins_with("travel/"):
		travel_requested.emit(id.trim_prefix("travel/"))
		return
	match id:
		"shop": smith_requested.emit()
		"leave": return
		"newbie_guide_page_2":
			page = id
			present("Newbie Guide","Look for the Hunter by the round keep on the west road. Press Q to check your quests.\n\nAsk the First City Teleporter for Pines to find Eclipse Seraph, or Flying Islands for the crystal golems. Fairy Brenda can bring you home.",[
				{"id":"leave","text":"Thanks!"}])
		"quest_accept","quest_complete":
			var accepting := id == "quest_accept"
			var error: String = client.quest(station,Quests.HUNT,accepting,quest_revision)
			if error:
				present("Hunter",error,[{"id":"back","text":"Back"},{"id":"leave","text":"Leave"}])
			elif accepting:
				_hunter(true)
			else:
				var quest: Dictionary = Quests.DEFINITIONS[Quests.HUNT]
				present("Quest completed",quest.complete_text+"\n\nReceived   "+Quests.rewards(client.catalog,quest),
					[{"id":"leave","text":"Farewell."}])
		"open_bank": bank_requested.emit()
		"submit","browse","orders": auction_requested.emit(id)
		"back": _home()
		"buy","sell","refine":
			page = id
			if id in ["buy","sell"] and RegionState.current_id() == "ruins2":
				auction_requested.emit("market_"+id)
				return
			_list()
		"cancel": _list()
		"accept":
			var error: String = client.trade(pending)
			if client.remote and error == "Waiting for server.":
				error = await client.remote.completed
			notice = (error if error else receipt)+"\n"
			_list()
		_:
			pending = intents[id]
			var detail: Dictionary = details[id]
			var verb: String = {"buy":"Buy","sell":"Sell one","craft":"Craft","refine":"Refine"}[page]
			var result: String = {"buy":"Bought","sell":"Sold one","craft":"Crafted","refine":"Refined"}[page]
			receipt = result+" "+detail.title+"."
			present(verb+"?",detail.title+"   ·   "+detail.cost,[
				{"id":"cancel","text":"Cancel"},
				{"id":"accept","text":verb,"item":detail.item,"icon":client.catalog.icon(detail.item)}])

func _hunter(accepted := false) -> void:
	if client.remote:
		present("Hunter","I have no work for you right now.",[{"id":"leave","text":"Farewell."}])
		return
	page = "hunter_intro"
	var quest: Dictionary = Quests.DEFINITIONS[Quests.HUNT]
	var snap: Dictionary = client.snapshot
	quest_revision = snap.rev
	var state: int = snap.quests.get(Quests.HUNT,Quests.State.NOT_STARTED)
	var text: String = quest.start_text
	var choices := []
	if state == Quests.State.NOT_STARTED:
		choices.append({"id":"quest_accept","text":"Accept quest  ·  "+quest.title})
	elif state == Quests.State.IN_PROGRESS:
		var ready := Quests.ready_to_finish(snap,Quests.HUNT)
		text = "You have the parts I need." if ready else quest.incomplete_text+" "+quest.hint
		if accepted:
			text = "Quest accepted. Press Q to check your progress.\n\n"+text
		text += "\n\nStraight Guards in your bag   %d / %d" % [Goods.count(snap.slots,"straight_guard"),quest.required.straight_guard]
		choices.append({"id":"quest_complete","text":"Turn in 5 Straight Guards","disabled":not ready})
	else:
		present("Hunter",quest.complete_text+"\n\n"+quest.title+"   ·   Completed",[{"id":"leave","text":"Goodbye."}])
		return
	text += "\nReward   "+Quests.rewards(client.catalog,quest)
	choices.append({"id":"leave","text":"Not right now."})
	present("Hunter",text,choices,590)
