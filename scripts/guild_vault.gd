extends Control
## The guild's part of the bank window. The server decides what is allowed.
const RpgStyle := preload("res://scripts/rpg_skin.gd")
const Cell := preload("res://scripts/inventory_slot.gd")
const SLOTS := 200
const COLUMNS := 7
const PITCH := 58
const WIDTH := 464.
const HINT := "Right-click uses your vault. Drag between your bag and the guild bank."
var desk: Control
var guild: Control
var title: Label
var info: Label
var gold: Label
var amount := LineEdit.new()
var put: Button
var take: Button
var lock: Button

func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	RpgStyle.surface(self,RpgStyle.Surface.NICHE,Rect2(0,0,WIDTH-12,615))
	title = _label(Rect2(18,6,140,34),20)
	RpgStyle.heading(title)
	info = _label(Rect2(160,6,274,34),14)
	info.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	info.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	var scroll := ScrollContainer.new()
	add_child(scroll)
	scroll.position = Vector2(18,46)
	scroll.size = Vector2(COLUMNS*PITCH+16,PITCH*6+20)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	RpgStyle.scrollbar(scroll.get_v_scroll_bar())
	var grid := Control.new()
	scroll.add_child(grid)
	grid.custom_minimum_size = Vector2(COLUMNS*PITCH,PITCH*ceili(SLOTS/float(COLUMNS)))
	for i in SLOTS:
		var cell := Cell.new()
		grid.add_child(cell)
		cell.position = Vector2(i%COLUMNS,i/COLUMNS)*PITCH
		cell.setup(desk,"g"+str(i),Vector2.ONE*(PITCH-4))
		desk.cells["g"+str(i)] = cell
	gold = _label(Rect2(18,420,416,34),18)
	add_child(amount)
	amount.position = Vector2(18,457)
	amount.size = Vector2(416,40)
	amount.placeholder_text = "Amount · blank is the whole stack"
	amount.max_length = 15
	RpgStyle.field(amount)
	put = _button(Rect2(18,507,203,42),"Deposit gold",_gold.bind("deposit_gold"))
	take = _button(Rect2(231,507,203,42),"Take gold",_gold.bind("withdraw_gold"))
	lock = _button(Rect2(18,559,416,40),"",_lock)

func _label(rect: Rect2, font_size: int) -> Label:
	var label := Label.new()
	add_child(label)
	label.position = rect.position
	label.size = rect.size
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.mouse_filter = MOUSE_FILTER_IGNORE
	label.add_theme_font_size_override("font_size",font_size)
	label.add_theme_color_override("font_color",RpgStyle.PALE)
	return label

func _button(rect: Rect2, text: String, fn: Callable) -> Button:
	var button := Button.new()
	add_child(button)
	RpgStyle.gild(button)
	button.text = text
	button.position = rect.position
	button.size = rect.size
	button.pressed.connect(fn)
	return button

## What lies in a slot such as "g12": item, owner and locked.
func row(id: String) -> Dictionary:
	return guild.bank.get("items",{}).get(id.substr(1).to_int(),{}) if id.begins_with("g") else {}

func refresh() -> void:
	var bank: Dictionary = guild.bank
	var me: Dictionary = bank.get("me",{})
	var selected: String = desk.selected
	for i in SLOTS:
		var id := "g"+str(i)
		var entry := row(id)
		var cell: Control = desk.cells[id]
		cell.display(entry.get("item",{}),id==selected,false)
		if entry.get("locked",false):
			cell.lock_icon.scale = Vector2.ONE*.55
			cell.lock_icon.position = Vector2(14,-14)
			cell.lock_icon.show()
	title.text = "Guild bank"
	gold.text = "Guild has    %d gold" % bank.get("gold",0)
	put.disabled = not me.get("deposit",false)
	take.disabled = not me.get("withdraw",false)
	if me and put.disabled and take.disabled and desk.status.text==HINT:
		desk.status.text = "Your guild has not given you access to its bank."
	lock.visible = me.get("role",0)>0
	lock.disabled = row(selected).is_empty()
	lock.text = "Unlock item" if row(selected).get("locked",false) else "Lock item for members"
	inspect(selected)

func inspect(id: String) -> void:
	var entry := row(id)
	info.text = "from "+entry.owner if entry else "%d / %d" % [guild.bank.get("items",{}).size(),SLOTS]

## Between the bag and the guild bank. Returns what is wrong, if anything.
func move(intent: Dictionary, dest: String) -> String:
	var inward: bool = dest.begins_with("g")
	if inward and intent.origin.begins_with("g"): return ""
	if dest.begins_with("v") or intent.origin.begins_with("v"):
		return "Put it into your bag first."
	var item: Dictionary = desk.cells[intent.origin].item
	if inward and desk.client.catalog.forbids(item.get("key",""),"no_trade"):
		return "This item cannot be traded. Use your own vault."
	var count: int = item.get("count",0)
	if amount.text.strip_edges():
		if _number()<1: return "Enter a positive whole number."
		count = mini(count,_number())
	if guild.net.guild_request("deposit_item" if inward else "withdraw_item",intent.uid,count,intent.src):
		amount.clear()
	return ""

func _number() -> int:
	var line := amount.text.strip_edges()
	return maxi(0,line.to_int()) if line.is_valid_int() else 0

func _gold(action: String) -> void:
	if _number()<1:
		desk.status.text = "Enter a positive whole number."
	elif guild.net.guild_request(action,0,_number()):
		amount.clear()

func _lock() -> void:
	var entry := row(desk.selected)
	if entry: guild.net.guild_request("lock",entry.item.uid,int(not entry.locked),desk.selected.substr(1))
