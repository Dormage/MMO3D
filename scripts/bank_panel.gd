extends "res://scripts/container_window.gd"
## The banker's window: bag, personal vault and, for guild members, the guild bank.
const GuildVault := preload("res://scripts/guild_vault.gd")
const HINT := "Drag to move or swap. Right-click a stack to transfer it."
var amount := LineEdit.new()
var balance: Label
var stored: Label
var vault_title: Label
var deposit: Button
var withdraw: Button
var shared: Control

func _ready() -> void:
	super()
	heading.text = "City Bank"
	vault_title = _label(Rect2(610,72,298,34),20)
	_grid("v",Goods.BANK_CAPACITY,5,Vector2(610,112),62)
	balance = _label(Rect2(44,431,250,38),18,true)
	stored = _label(Rect2(302,431,252,38),18,true)
	stored.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	window.add_child(amount)
	amount.position = Vector2(44,473)
	amount.size = Vector2(230,44)
	amount.placeholder_text = "Gold amount"
	amount.max_length = 19
	RpgStyle.field(amount)
	_button(Rect2(284,473,129,44),"All carried",_all.bind(true))
	_button(Rect2(422,473,132,44),"All stored",_all.bind(false))
	deposit = _button(Rect2(44,529,250,46),"Deposit gold",_gold.bind(true),true)
	withdraw = _button(Rect2(304,529,250,46),"Withdraw gold",_gold.bind(false))

func open() -> void:
	selected = ""
	amount.clear()
	status.text = HINT
	if not client.snapshot_changed.is_connected(_changed):
		client.snapshot_changed.connect(_changed)
	move_to_front()
	show()
	_join(get_tree().get_first_node_in_group("guild_window"))
	_layout()
	_refresh()

func _changed() -> void:
	if visible: _refresh()

## Show the guild bank next to the vault while the player is in a guild.
func _join(guild: Control) -> void:
	var member: bool = guild != null and guild.member()
	if member:
		if not shared:
			shared = GuildVault.new()
			shared.desk = self
			shared.guild = guild
			shared.position = Vector2(DIM.x-12,66)
			window.add_child(shared)
		guild.desk = self
		guild.bank = {}
		guild.net.guild_request("bank")
		status.text = GuildVault.HINT
	if shared: shared.visible = member
	window.size.x = DIM.x+(GuildVault.WIDTH if member else 0.)
	close.position.x = window.size.x-59
	heading.size.x = window.size.x-67

## The guild window passes on what the server says about the guild.
func guild_changed() -> void:
	if not visible: return
	if shared.visible != shared.guild.member():
		_join(shared.guild)
		_layout()
	_refresh()

func cancel() -> void:
	if shared and shared.visible: shared.guild.net.guild_request("bank_close")
	super()

func _layout() -> void:
	if not visible or size.x < 32 or size.y < 32:
		return
	window.scale = Vector2.ONE*minf(1.,minf((size.x-28)/window.size.x,(size.y-28)/DIM.y))
	_center()

func _input(event: InputEvent) -> void:
	if visible and event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		cancel()

func _refresh() -> void:
	var snap: Dictionary = client.snapshot
	var used := 0
	if selected.begins_with("g") and shared.row(selected).is_empty():
		selected = ""
	for id in cells:
		if id.begins_with("g"): continue
		var vault: bool = id.begins_with("v")
		var item: Dictionary = snap.vault.get(id.substr(1),{}) if vault else snap.slots.get(id,{})
		if not vault and not item.is_empty():
			used += 1
		cells[id].display(item,id == selected,false)
	bag_title.text = "Inventory    %d / %d" % [used,Catalog.CAPACITY]
	vault_title.text = "Vault    %d / %d" % [snap.vault.size(),Goods.BANK_CAPACITY]
	balance.text = "Carried    %d gold" % snap.gold
	stored.text = "Stored    %d gold" % snap.bank_gold
	if shared and shared.visible: shared.refresh()
	inspect(selected)

func inspect(id: String) -> void:
	if shared: shared.inspect(id)
	if not cells.has(id) or cells[id].item.is_empty():
		detail.text = "Select an item to inspect it"
	else:
		var item: Dictionary = cells[id].item
		detail.text = "T%d   %s" % [item.tier,client.catalog.title(item)]

func select_slot(id: String) -> void:
	selected = id
	_refresh()

func drag_intent(id: String) -> Dictionary:
	if id.begins_with("g"):
		return {"origin":id,"src":id.trim_prefix("g"),"uid":cells[id].item.uid}
	return {"bank":Goods.BANK_ID,"action":"bank_item","from":int(id.begins_with("v")),
		"origin":id,"src":id.trim_prefix("v"),"uid":cells[id].item.uid,"rev":client.snapshot.rev}

func activate(id: String) -> void:
	transfer(drag_intent(id),"")

func transfer(intent: Dictionary, dest: String) -> void:
	if intent.origin.begins_with("g") or dest.begins_with("g"):
		status.text = shared.move(intent,dest)
		return
	var target: int = 1-intent.from if dest == "" else int(dest.begins_with("v"))
	var error: String = client.bank(intent.merged({"to":target,"dest":dest.trim_prefix("v")}))
	if client.remote and error == "Waiting for server.":
		error = await client.remote.completed
	if error:
		status.text = error
	else:
		selected = dest
		status.text = HINT
	_refresh()

func _all(carried: bool) -> void:
	amount.text = str(client.snapshot.gold if carried else client.snapshot.bank_gold)

func _gold(inward: bool) -> void:
	var value := amount.text.strip_edges()
	if not value.is_valid_int() or value.to_int() <= 0 or str(value.to_int()) != value.trim_prefix("+").lstrip("0"):
		status.text = "Enter a positive whole amount of gold."
		return
	var error: String = client.bank({"bank":Goods.BANK_ID,"action":"bank_gold","deposit":inward,
		"amount":value.to_int(),"rev":client.snapshot.rev})
	if client.remote and error == "Waiting for server.":
		error = await client.remote.completed
	status.text = error if error else ("%s %s gold." % ["Deposited" if inward else "Withdrew",value])
	if not error:
		amount.clear()
	_refresh()
