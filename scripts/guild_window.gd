extends "res://scripts/rpg_window.gd"
## The guild: members, shared bank, requests and settings. Without a guild, the
## directory and everything needed to join or found one. The server decides
## what is allowed; this window only hides what would be refused.
const Goods := preload("res://scripts/town_goods.gd")
const Catalog := preload("res://scripts/item_catalog.gd")
const Cell := preload("res://scripts/inventory_slot.gd")
const DIM := Vector2(1010,706)
const ROLES := ["Member","Manager","Owner"]
const SLOTS := 200
const LIMIT := 50
const COLUMNS := {"name":260,"role":110,"tier":70,"seen":150}
const AMOUNT_HINT := "Amount · blank is the whole stack"
var net: Node
var client: Node
var game: Node
## The answers of the server, kept while the window is closed.
var home := {"me":{},"members":[],"invites":[],"applications":[],"mail":0}
var bank := {}
var history := []
var directory := []
var page := ""
var asked := 0
var sorting := "role"
var backwards := false
var selected := ""
var cells := {}
var tabs := HBoxContainer.new()
var content := Control.new()
var status := Label.new()
var confirm := preload("res://scripts/rpg_dialog.gd").new()
var pending := Callable()
var search := ""
var typed := {}
var fields := {}
var bank_page: Control
var bank_info: Label
var bank_gold: Label
var bag_gold: Label
var amount := LineEdit.new()
var lock := Button.new()
var bank_buttons := {}

func _ready() -> void:
	super()
	add_to_group("guild_window")
	client = net.state.inventory
	game = net.get_parent()
	window.size = DIM
	heading.size = Vector2(DIM.x-67,62)
	close.position = Vector2(DIM.x-59,23)
	window.add_child(tabs)
	tabs.position = Vector2(26,66)
	tabs.size = Vector2(DIM.x-52,36)
	tabs.add_theme_constant_override("separation",6)
	RpgStyle.surface(window,RpgStyle.Surface.LEATHER,Rect2(24,110,DIM.x-48,536))
	window.add_child(content)
	content.position = Vector2(40,124)
	content.size = Vector2(DIM.x-80,508)
	window.add_child(status)
	status.position = Vector2(40,652)
	status.size = Vector2(DIM.x-80,34)
	status.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	status.mouse_filter = MOUSE_FILTER_IGNORE
	status.add_theme_font_size_override("font_size",16)
	add_child(confirm)
	confirm.chosen.connect(func(id: Variant):
		if id=="yes": pending.call())
	client.snapshot_changed.connect(func():
		if visible and page=="bank": _fill_bank())
	_build_bank()

func _process(_delta: float) -> void:
	if net.self_id != asked:
		asked = net.self_id
		if asked: net.guild_request("home")
	if visible and net.arena and net.arena.active:
		cancel()

func _input(event: InputEvent) -> void:
	if not visible or confirm.visible or _chatting() or not event is InputEventKey or not event.pressed or event.echo:
		return
	var typing: bool = get_viewport().gui_get_focus_owner() is LineEdit
	if event.keycode == KEY_ESCAPE or (not typing and event.keycode == get_node("/root/Controls").key(KEY_U)):
		get_viewport().set_input_as_handled()
		cancel()

func _layout() -> void:
	if not visible or size.x < 32 or size.y < 32:
		return
	window.scale = Vector2.ONE*minf(1.,minf((size.x-28)/DIM.x,(size.y-28)/DIM.y))
	_center()

func open() -> void:
	status.text = ""
	net.guild_request("home")
	move_to_front()
	show()
	_layout()
	_show(page if page in _pages() else _pages()[0])

func cancel() -> void:
	if page=="bank": net.guild_request("bank_close")
	super()

func member() -> bool:
	return not home.me.is_empty()

func manages() -> bool:
	return member() and home.me.role>0

func owns() -> bool:
	return member() and home.me.role==2

func can_invite(shown_name: String) -> bool:
	return manages() and not shown_name.begins_with("[%s] " % home.me.tag)

func receive(data: Dictionary) -> void:
	match data.type:
		"home":
			var was := member()
			home = data
			if net.chat: net.chat.guild_tab(member())
			_badge()
			if visible:
				var known := _pages()
				if was!=member() or page not in known:
					typed.clear()
					_show(known[0])
				elif page!="bank": _show(page,true)
				else: _tabs()
		"bank":
			bank = data
			if visible and page=="bank": _fill_bank()
		"log":
			history = data.rows
			if visible and page=="log": _show(page,true)
		"directory":
			directory = data.rows
			if visible and page=="directory": _list_directory()
		"notice":
			if visible: _say(data.text,data.ok)
			elif net.chat: net.chat.notice(data.text)
			if data.ok:
				typed.clear()
				for key in fields:
					if is_instance_valid(fields[key]) and key in ["invite"]: fields[key].clear()

func _say(text: String, good := true) -> void:
	status.text = text
	status.add_theme_color_override("font_color",RpgStyle.PALE if good else Color("ff9486"))

## Something waits for an answer.
func _waiting() -> int:
	return home.mail+(home.applications.size() if manages() else 0 if member() else home.invites.size())

func _badge() -> void:
	for button in get_tree().get_nodes_in_group("guild_button"):
		var dot: Panel = button.get_node_or_null("Dot")
		if not dot:
			dot = Panel.new()
			dot.name = "Dot"
			dot.mouse_filter = MOUSE_FILTER_IGNORE
			dot.size = Vector2(11,11)
			var red := RpgStyle.box(Color("ff3349"),Color("ffb0a0"))
			red.set_corner_radius_all(6)
			dot.add_theme_stylebox_override("panel",red)
			button.add_child(dot)
			dot.position = Vector2(-3,-3)
		dot.visible = _waiting()>0
		button.tooltip_text = get_node("/root/Controls").label(KEY_U)+"     "+(home.me.name if member() else "Guild")

func _pages() -> Array:
	if not member(): return ["join","directory","found"]
	if manages(): return ["members","bank","requests","log","directory","settings"]
	return ["members","bank","directory"]

func _tabs() -> void:
	heading.text = "%s   [%s]" % [home.me.name,home.me.tag] if member() else "Guild"
	for child in tabs.get_children(): child.queue_free()
	var names := {"join":"Invitations","directory":"Find a guild" if not member() else "Guilds","found":"Found a guild","members":"Members",
		"bank":"Guild bank","requests":"Requests","log":"Bank log","settings":"Settings"}
	for id in _pages():
		var title: String = names[id]
		if id=="join" and home.invites: title += "  (%d)" % home.invites.size()
		if id=="requests" and home.applications: title += "  (%d)" % home.applications.size()
		var button := _button(tabs,title,_show.bind(id),id==page)
		button.custom_minimum_size = Vector2(122,34)
	if home.mail:
		_button(tabs,"Collect returned things  (%d)" % home.mail,net.guild_request.bind("collect"),true)

func _show(id: String, again := false) -> void:
	if page=="bank" and id!="bank": net.guild_request("bank_close")
	if not again:
		typed.clear()
		status.text = ""
	else:
		for key in fields:
			if is_instance_valid(fields[key]): typed[key] = fields[key].text
	var focus := ""
	for key in fields:
		if is_instance_valid(fields[key]) and fields[key].has_focus(): focus = key
	page = id
	_tabs()
	bank_page.visible = id=="bank"
	var place := _scrolled()
	for child in content.get_children():
		if child!=bank_page:
			content.remove_child(child)
			child.queue_free()
	fields = {}
	match id:
		"members": _members()
		"bank":
			if not again: net.guild_request("bank")
			_fill_bank()
		"requests": _requests()
		"log":
			if not again: net.guild_request("log")
			_log()
		"directory":
			if not again: net.guild_request("directory",0,0,search)
			_directory()
		"settings": _settings()
		"join": _join()
		"found": _found()
	if again:
		if fields.has(focus):
			fields[focus].grab_focus()
			fields[focus].caret_column = fields[focus].text.length()
		_scroll_to.call_deferred(place)

func _scrolled() -> int:
	var list := content.find_child("List",false,false) as ScrollContainer
	return list.scroll_vertical if list else 0

func _scroll_to(place: int) -> void:
	var list := content.find_child("List",false,false) as ScrollContainer
	if list: list.scroll_vertical = place

# --- Small building blocks

func _button(parent: Node, text: String, fn: Callable, primary := false) -> Button:
	var button := Button.new()
	parent.add_child(button)
	RpgStyle.gild(button,primary,10,10)
	button.text = text
	button.focus_mode = FOCUS_NONE
	button.pressed.connect(fn)
	return button

func _text(parent: Node, text: String, width := 0., color := RpgStyle.PALE, font_size := 16) -> Label:
	var label := Label.new()
	parent.add_child(label)
	label.text = text
	label.custom_minimum_size.x = width
	label.clip_text = width>0
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.size_flags_vertical = SIZE_FILL
	label.mouse_filter = MOUSE_FILTER_IGNORE
	label.add_theme_font_size_override("font_size",font_size)
	label.add_theme_color_override("font_color",color)
	return label

func _field(parent: Node, key: String, hint: String, length: int, width: float, fn: Callable) -> LineEdit:
	var edit := LineEdit.new()
	parent.add_child(edit)
	RpgStyle.field(edit)
	edit.placeholder_text = hint
	edit.max_length = length
	edit.custom_minimum_size = Vector2(width,38)
	edit.text = typed.get(key,"")
	edit.text_submitted.connect(func(_line: String): fn.call())
	fields[key] = edit
	return edit

func _row(parent: Node, at := Vector2.INF) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation",10)
	parent.add_child(row)
	if at.is_finite():
		row.position = at
		row.size = Vector2(content.size.x,38)
	return row

func _list(rect: Rect2) -> VBoxContainer:
	var scroll := ScrollContainer.new()
	scroll.name = "List"
	content.add_child(scroll)
	scroll.position = rect.position
	scroll.size = rect.size
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	RpgStyle.scrollbar(scroll.get_v_scroll_bar())
	var rows := VBoxContainer.new()
	rows.size_flags_horizontal = SIZE_EXPAND_FILL
	rows.add_theme_constant_override("separation",4)
	scroll.add_child(rows)
	return rows

## One line of a list on its own darker strip.
func _line(rows: Node) -> HBoxContainer:
	var strip := PanelContainer.new()
	var face := RpgStyle.box(Color("1d0d0780"),Color("8a5a3040"))
	face.content_margin_left = 12
	face.content_margin_right = 8
	face.content_margin_top = 3
	face.content_margin_bottom = 3
	strip.add_theme_stylebox_override("panel",face)
	rows.add_child(strip)
	strip.custom_minimum_size.y = 38
	return _row(strip)

func _space(row: Node) -> void:
	var gap := Control.new()
	gap.size_flags_horizontal = SIZE_EXPAND_FILL
	gap.mouse_filter = MOUSE_FILTER_IGNORE
	row.add_child(gap)

func _heading(parent: Node, text: String) -> Label:
	var label := RpgStyle.heading(_text(parent,text,0,RpgStyle.GOLD,18))
	return label

func _ask(title: String, text: String, yes: String, fn: Callable) -> void:
	pending = fn
	confirm.move_to_front()
	confirm.present(title,text,[{"id":"yes","text":yes},{"id":"no","text":"Cancel"}],560)

func _ago(at: int) -> String:
	if at<=0: return "Not yet"
	var minutes := maxi(0,int(home.now)-at)/60000
	if minutes<60: return "%d min ago" % maxi(1,minutes)
	if minutes<48*60: return "%d h ago" % (minutes/60)
	return "%d days ago" % (minutes/1440)

func _left(until: int) -> String:
	var hours := maxi(0,until-int(home.now))/3600000
	return "%d days left" % (hours/24) if hours>=48 else "%d h left" % maxi(1,hours)

# --- Members

func _members() -> void:
	var note := _text(content,home.motd if home.motd else "No message of the day.",0,RpgStyle.GOLD if home.motd else RpgStyle.MUTED)
	note.size = Vector2(content.size.x,44)
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var head := _row(content,Vector2(12,50))
	for key in COLUMNS:
		var title: String = {"name":"Name","role":"Role","tier":"Gear","seen":"Last online"}[key]
		var arrow := ("  ▲" if backwards else "  ▼") if sorting==key else ""
		var button := _button(head,title+arrow,_sort.bind(key))
		button.custom_minimum_size = Vector2(COLUMNS[key],30)
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_text(head,"Add to bank",96,RpgStyle.MUTED,14)
	_text(head,"Take",50,RpgStyle.MUTED,14)
	var rows := _list(Rect2(0,88,content.size.x,366))
	for row in _sorted():
		_member(_line(rows),row)
	var foot := _row(content,Vector2(0,466))
	_text(foot,"%d / %d members  ·  %d online" % [home.members.size(),LIMIT,home.members.filter(func(row): return row.online).size()],230)
	if manages():
		_field(foot,"invite","Character name",24,240,_invite)
		_button(foot,"Invite",_invite,true)
	_space(foot)
	if not owns():
		_button(foot,"Leave guild",func(): _ask("Leave the guild?","What you put into the guild bank stays there.","Leave",net.guild_request.bind("leave")))

func _sort(key: String) -> void:
	backwards = not backwards if sorting==key else false
	sorting = key
	_show(page,true)

func _sorted() -> Array:
	var rows: Array = home.members.duplicate()
	rows.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		var left: Variant = -int(a[sorting]) if sorting!="name" else a.name.to_lower()
		var right: Variant = -int(b[sorting]) if sorting!="name" else b.name.to_lower()
		if sorting=="seen" and a.online!=b.online: return b.online if backwards else a.online
		if left==right or (sorting=="seen" and a.online): return a.name.to_lower()<b.name.to_lower()
		return left>right if backwards else left<right)
	return rows

func _member(line: HBoxContainer, row: Dictionary) -> void:
	_text(line,row.name,COLUMNS.name-12,RpgStyle.PALE if row.online else RpgStyle.MUTED)
	_text(line,ROLES[row.role],COLUMNS.role,RpgStyle.GOLD if row.role else RpgStyle.PALE)
	_text(line,"T%d" % row.tier if row.tier else "–",COLUMNS.tier)
	_text(line,"Online" if row.online else _ago(row.seen),COLUMNS.seen,Color("8fe388") if row.online else RpgStyle.MUTED)
	var below: bool = manages() and row.role<home.me.role
	for key in ["deposit","withdraw"]:
		var holder := Control.new()
		line.add_child(holder)
		holder.custom_minimum_size.x = 96 if key=="deposit" else 50
		var box := Button.new()
		holder.add_child(box)
		RpgStyle.gild(box)
		box.toggle_mode = true
		box.button_pressed = row[key]
		box.disabled = not below
		box.focus_mode = FOCUS_NONE
		box.position = Vector2(20 if key=="deposit" else 4,3)
		box.size = Vector2(25,25)
		box.draw.connect(func():
			if box.button_pressed:
				box.draw_polyline(PackedVector2Array([Vector2(6,13),Vector2(11,18),Vector2(19,7)]),RpgStyle.GOLD if below else RpgStyle.MUTED,3,true))
		box.tooltip_text = "May put things into the guild bank" if key=="deposit" else "May take things from the guild bank"
		box.toggled.connect(func(on: bool):
			var bits: int = int(on if key=="deposit" else row.deposit)+2*int(on if key=="withdraw" else row.withdraw)
			net.guild_request("permissions",row.id,bits))
	_space(line)
	if not below: return
	var menu := MenuButton.new()
	line.add_child(menu)
	RpgStyle.gild(menu,false,10,10)
	menu.flat = false
	menu.text = "Manage"
	menu.focus_mode = FOCUS_NONE
	var popup := menu.get_popup()
	popup.add_theme_stylebox_override("panel",RpgStyle.box(Color("2f180e"),Color("b67c40"),5))
	popup.add_theme_stylebox_override("hover",RpgStyle.box(Color("77401c"),RpgStyle.GOLD,4))
	var choices := []
	if owns():
		choices.append(["Remove as manager","demote"] if row.role else ["Make manager","promote"])
		choices.append(["Make owner","transfer"])
	choices.append(["Remove from guild","kick"])
	for choice in choices: popup.add_item(choice[0])
	popup.index_pressed.connect(func(index: int): _manage(choices[index][1],row))

func _manage(action: String, row: Dictionary) -> void:
	var send: Callable = net.guild_request.bind(action,row.id)
	match action:
		"transfer": _ask("Hand over the guild?","%s becomes the owner and you become a manager. Only they can give it back." % row.name,"Hand over",send)
		"kick": _ask("Remove %s?" % row.name,"What they put into the guild bank stays there.","Remove",send)
		_: send.call()

func _invite() -> void:
	var who: String = fields.invite.text.strip_edges()
	if who: net.guild_request("invite",0,0,who)

# --- Requests, invitations and the directory

func _pending(rows: Node, items: Array, empty: String, buttons: Array) -> void:
	if items.is_empty(): _text(rows,empty,0,RpgStyle.MUTED)
	for item in items:
		var line := _line(rows)
		_text(line,item.name,240)
		_text(line,item.note,230,RpgStyle.MUTED)
		_text(line,_left(item.until),130,RpgStyle.MUTED)
		_space(line)
		for button in buttons:
			_button(line,button[0],net.guild_request.bind(button[1],item.id),button.size()>2)

func _requests() -> void:
	var rows := _list(Rect2(Vector2.ZERO,content.size))
	_heading(rows,"Players who want to join")
	_pending(rows,home.applications,"Nobody applied.",[["Accept","admit",true],["Decline","reject"]])
	_heading(rows,"Your open invitations")
	_pending(rows,home.invites,"No open invitations. Invite someone on the Members page or by clicking them.",[["Cancel","cancel_invite"]])

func _join() -> void:
	var rows := _list(Rect2(Vector2.ZERO,content.size))
	_heading(rows,"Guilds that invite you")
	_pending(rows,home.invites,"No invitations. You can apply to a guild or found your own.",[["Join","accept",true],["Decline","decline"]])
	_heading(rows,"Your applications")
	_pending(rows,home.applications,"No open applications.",[["Withdraw","withdraw_application"]])

func _directory() -> void:
	var row := _row(content,Vector2.ZERO)
	var edit := _field(row,"search","Search by name or tag",24,320,_search)
	edit.text = search
	_button(row,"Search",_search,true)
	_list(Rect2(0,50,content.size.x,content.size.y-50))
	_list_directory()

func _search() -> void:
	search = fields.search.text.strip_edges()
	net.guild_request("directory",0,0,search)

func _list_directory() -> void:
	var rows := content.get_node("List").get_child(0)
	for child in rows.get_children(): child.queue_free()
	if directory.is_empty(): _text(rows,"No guild found.",0,RpgStyle.MUTED)
	for guild in directory:
		var line := _line(rows)
		_text(line,"[%s]" % guild.tag,80,RpgStyle.GOLD)
		_text(line,guild.name,300)
		_text(line,"%d / %d members" % [guild.members,LIMIT],160,RpgStyle.MUTED)
		_space(line)
		if member(): continue
		var action := "withdraw_application" if guild.applied else "apply"
		var button := _button(line,"Withdraw application" if guild.applied else "Apply",func():
			net.guild_request(action,guild.id)
			net.guild_request("directory",0,0,search),not guild.applied)
		button.disabled = not guild.applied and guild.members>=LIMIT

# --- Founding and settings

func _named(rows: Node, button: String, fn: Callable) -> Button:
	var row := _row(rows)
	_field(row,"name","Guild name",24,330,fn)
	var tag := _field(row,"tag","TAG",4,90,fn)
	tag.text_changed.connect(func(text: String):
		var caret := tag.caret_column
		tag.text = text.to_upper()
		tag.caret_column = caret)
	return _button(row,button,fn,true)

func _found() -> void:
	var rows := _list(Rect2(Vector2.ZERO,content.size))
	_heading(rows,"Found a guild")
	_text(rows,"The name has 3 to 24 letters or digits. The tag has up to 4 and stands in front of every member’s name.\nIt costs nothing.",0)
	_named(rows,"Found guild",func(): net.guild_request("create",0,0,fields.name.text,fields.tag.text))

func _settings() -> void:
	var rows := _list(Rect2(Vector2.ZERO,content.size))
	_heading(rows,"Message of the day")
	if not typed.has("motd"): typed.motd = home.motd
	var save := func(): net.guild_request("motd",0,0,fields.motd.text)
	var row := _row(rows)
	_field(row,"motd","Every member sees this",240,740,save)
	_button(row,"Save",save,true)
	if not owns(): return
	_heading(rows,"Name and tag")
	if not typed.has("name"): typed.name = home.me.name
	if not typed.has("tag"): typed.tag = home.me.tag
	var rename := _named(rows,"Rename",func(): net.guild_request("rename",0,0,fields.name.text,fields.tag.text))
	if home.rename_at>home.now:
		rename.disabled = true
		_text(rows,"You can rename the guild again in: "+_left(home.rename_at),0,RpgStyle.MUTED)
	else: _text(rows,"Possible once a week.",0,RpgStyle.MUTED)
	_heading(rows,"Disband")
	_text(rows,"Items go back to whoever put them into the bank. The gold is shared equally.",0,RpgStyle.MUTED)
	_button(_row(rows),"Disband guild",func(): _ask("Disband %s?" % home.me.name,"This cannot be undone. Items go back to whoever put them into the bank, or to you if they left. The gold is shared equally between all members.","Disband",net.guild_request.bind("disband")))

# --- Bank

func _log() -> void:
	var rows := _list(Rect2(Vector2.ZERO,content.size))
	if history.is_empty(): _text(rows,"Nothing has been moved yet.",0,RpgStyle.MUTED)
	var zone: int = Time.get_time_zone_from_system().bias*60
	for entry in history:
		var line := _line(rows)
		_text(line,Time.get_datetime_string_from_unix_time(int(entry.at/1000)+zone,true).left(16),160,RpgStyle.MUTED)
		_text(line,entry.name,230)
		_text(line,"added" if entry.deposit else "took",70,Color("8fe388") if entry.deposit else Color("ffb27a"))
		var what := "%d gold" % entry.amount
		if entry.key:
			what = client.catalog.title({"key":entry.key,"tier":entry.tier,"count":entry.amount}) if client.catalog.rows.has(entry.key) else entry.key
			what = "T%d  %s" % [entry.tier,what]
		_text(line,what,380,RpgStyle.PALE if entry.key else RpgStyle.GOLD)

func _build_bank() -> void:
	bank_page = Control.new()
	content.add_child(bank_page)
	bank_page.size = content.size
	bank_page.hide()
	var place := func(node: Control, rect: Rect2) -> void:
		node.position = rect.position
		node.custom_minimum_size = rect.size
		node.size = rect.size
	place.call(_heading(bank_page,"Your bag"),Rect2(0,0,200,28))
	place.call(_heading(bank_page,"Guild bank"),Rect2(440,0,200,28))
	bank_info = _text(bank_page,"",0,RpgStyle.MUTED,14)
	place.call(bank_info,Rect2(560,0,370,28))
	bank_info.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	for i in Catalog.CAPACITY:
		_cell(bank_page,str(i),Vector2(i%7,i/7)*59+Vector2(0,34))
	var scroll := ScrollContainer.new()
	bank_page.add_child(scroll)
	scroll.position = Vector2(440,34)
	scroll.size = Vector2(490,474)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	RpgStyle.scrollbar(scroll.get_v_scroll_bar())
	var grid := Control.new()
	scroll.add_child(grid)
	grid.custom_minimum_size = Vector2(472,59*ceili(SLOTS/8.))
	for i in SLOTS:
		_cell(grid,"g"+str(i),Vector2(i%8,i/8)*59)
	bag_gold = _text(bank_page,"",0)
	place.call(bag_gold,Rect2(0,336,205,30))
	bank_gold = _text(bank_page,"",0)
	place.call(bank_gold,Rect2(205,336,205,30))
	bank_gold.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	bank_page.add_child(amount)
	RpgStyle.field(amount)
	amount.max_length = 15
	amount.placeholder_text = AMOUNT_HINT
	place.call(amount,Rect2(0,370,410,38))
	for entry in [["deposit_gold","Deposit gold",Rect2(0,416,200,40)],["withdraw_gold","Take gold",Rect2(210,416,200,40)]]:
		var button := _button(bank_page,entry[1],_gold.bind(entry[0]))
		place.call(button,entry[2])
		bank_buttons[entry[0]] = button
	bank_page.add_child(lock)
	RpgStyle.gild(lock)
	lock.focus_mode = FOCUS_NONE
	lock.pressed.connect(_lock)
	place.call(lock,Rect2(0,464,410,40))

func _cell(parent: Node, id: String, at: Vector2) -> void:
	var cell := Cell.new()
	parent.add_child(cell)
	cell.position = at
	cell.setup(self,id,Vector2.ONE*55)
	cells[id] = cell

func _fill_bank() -> void:
	if bank.is_empty() or client.snapshot.is_empty(): return
	if selected.begins_with("g") and not bank.items.has(selected.substr(1).to_int()): selected = ""
	for id: String in cells:
		var shared := id.begins_with("g")
		var row: Dictionary = bank.items.get(id.substr(1).to_int(),{}) if shared else {}
		var item: Dictionary = row.get("item",{}) if shared else client.snapshot.slots.get(id,{})
		cells[id].display(item,id==selected,false)
		if shared and row.get("locked",false):
			var mark: Control = cells[id].lock_icon
			mark.scale = Vector2.ONE*.55
			mark.position = Vector2(14,-14)
			mark.show()
	bag_gold.text = "You carry  %d gold" % client.snapshot.gold
	bank_gold.text = "Guild has  %d gold" % bank.gold
	bank_buttons.deposit_gold.disabled = not bank.near or not bank.me.deposit
	bank_buttons.withdraw_gold.disabled = not bank.near or not bank.me.withdraw
	inspect(selected)
	lock.visible = bank.me.role>0
	var chosen: Dictionary = bank.items.get(selected.substr(1).to_int(),{}) if selected.begins_with("g") else {}
	lock.disabled = chosen.is_empty()
	lock.text = "Unlock item" if chosen.get("locked",false) else "Lock item for members"
	if not bank.near: _say("Stand next to a banker to move items and gold.")
	elif not bank.me.deposit and not bank.me.withdraw: _say("Your guild has not given you access to move things.")
	elif not status.text or status.text.begins_with("Stand next"): _say("Right-click or drag to move an item.")

func inspect(id: String) -> void:
	var row: Dictionary = bank.get("items",{}).get(id.substr(1).to_int(),{}) if id.begins_with("g") else {}
	bank_info.text = "from %s%s" % [row.owner,"   ·   locked" if row.locked else ""] if row else "%d / %d" % [bank.get("items",{}).size(),SLOTS]

func select_slot(id: String) -> void:
	selected = "" if cells[id].item.is_empty() else id
	_fill_bank()

func drag_intent(id: String) -> Dictionary:
	return {"origin":id,"src":id.trim_prefix("g"),"uid":cells[id].item.uid}

func activate(id: String) -> void:
	transfer(drag_intent(id),"" if id.begins_with("g") else "g")

func transfer(intent: Dictionary, dest: String) -> void:
	var inward: bool = not intent.origin.begins_with("g")
	if inward != dest.begins_with("g"): return
	if inward and client.catalog.forbids(cells[intent.origin].item.get("key",""),"no_trade"):
		_say("This item cannot be traded. Use your personal bank.",false)
		return
	var stack: int = cells[intent.origin].item.get("count",0)
	var count := stack
	if amount.text.strip_edges():
		count = _number()
		if count<1: return
	if net.guild_request("deposit_item" if inward else "withdraw_item",intent.uid,mini(count,stack),intent.src):
		amount.clear()

func _number() -> int:
	var line := amount.text.strip_edges()
	if not line.is_valid_int() or line.to_int()<=0:
		_say("Enter a positive whole number.",false)
		return 0
	return line.to_int()

func _gold(action: String) -> void:
	var gold := _number()
	if gold and net.guild_request(action,0,gold): amount.clear()

func _lock() -> void:
	var row: Dictionary = bank.items.get(selected.substr(1).to_int(),{})
	if row: net.guild_request("lock",row.item.uid,int(not row.locked),selected.substr(1))
