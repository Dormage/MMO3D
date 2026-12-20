extends Control
## The server returns total gold and units for nonempty buckets only.
const RpgStyle := preload("res://scripts/rpg_skin.gd")
const PERIODS := [1,7,28]
const PLOT := Rect2(93,56,303,107)
var days := 7
var product := {}
var data := {}
var message := ""
var port: RefCounted
var generation := 0
var buttons := []
var hover := -1
var refresh_ticket := -1

func _ready() -> void:
	for i in PERIODS.size():
		var b := Button.new()
		add_child(b)
		buttons.append(b)
		b.position = Vector2(6+i*134,0)
		b.size = Vector2(124,33)
		b.text = ["24 hours","7 days","28 days"][i]
		b.pressed.connect(_period.bind(PERIODS[i]))
	mouse_exited.connect(func(): hover = -1; queue_redraw())

func _period(value: int) -> void:
	days = value
	select(port,product)

func select(remote: RefCounted,item: Dictionary) -> void:
	generation += 1
	var ticket := generation
	if port != remote:
		if port and port.history_received.is_connected(_receive):
			port.history_received.disconnect(_receive)
			port.auction_traded.disconnect(_trade)
		port = remote
		if port:
			port.history_received.connect(_receive)
			port.auction_traded.connect(_trade)
	product = item
	data = {}
	hover = -1
	for i in buttons.size(): RpgStyle.gild(buttons[i],days==PERIODS[i])
	message = "Loading completed trades…"
	queue_redraw()
	# Coalesce quick switches without competing with inventory operations.
	await get_tree().create_timer(.16).timeout
	if ticket != generation or not is_visible_in_tree(): return
	if port and is_instance_valid(port.connection) and port.connection.send_json(0x0210,{"key":item.key,"tier":item.tier,"days":days}):
		await get_tree().create_timer(5).timeout
	if ticket == generation and data.is_empty():
		message = "History unavailable. Select a period to retry."
		queue_redraw()

func _trade(key: String,tier: int) -> void:
	if not is_visible_in_tree() or product.key!=key or product.tier!=tier or refresh_ticket==generation: return
	# Keep the last graph visible and batch bursts of fills into one read.
	refresh_ticket = generation
	var ticket := generation
	await get_tree().create_timer(.35).timeout
	if ticket!=generation: return
	refresh_ticket = -1
	if not is_visible_in_tree(): return
	if port and is_instance_valid(port.connection):
		port.connection.send_json(0x0210,{"key":key,"tier":tier,"days":days})

func _receive(reply: Dictionary) -> void:
	if not is_visible_in_tree() or reply.key != product.key or reply.tier != product.tier or reply.days != days: return
	data = reply
	message = "No sales in this period." if data.points.is_empty() else ""
	queue_redraw()

func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		var index := floori((event.position.x-PLOT.position.x)/PLOT.size.x*(24 if days==1 else days)) if PLOT.has_point(event.position) else -1
		if index != hover:
			hover = index
			queue_redraw()

func _text(x:float,y:float,value:String,color:=RpgStyle.PALE) -> void:
	draw_string(get_theme_default_font(),Vector2(x,y),value,HORIZONTAL_ALIGNMENT_LEFT,-1,14,color)

func _draw() -> void:
	if message or data.is_empty():
		_text(12,107,message)
		return
	var count := 24 if days==1 else days
	var units := 0
	var gold := 0
	var low := INF
	var high := 0.0
	var peak := 1
	for p in data.points:
		units += p.units
		gold += p.gold
		var price: float = float(p.gold)/p.units
		low = minf(low,price)
		high = maxf(high,price)
		peak = maxi(peak,p.units)
	var margin := maxf(.5,(high-low)*.12)
	low = maxf(0,low-margin)
	high += margin
	for i in 3:
		var y := PLOT.position.y+PLOT.size.y*i*.5
		draw_line(Vector2(PLOT.position.x,y),Vector2(PLOT.end.x,y),Color("a2805b77"))
		var tick := lerpf(high,low,i*.5)
		_text(0,y+5,("%.1f" % tick) if tick<100000 else (str(roundi(tick))),RpgStyle.MUTED)
	var width := PLOT.size.x/count
	var previous := Vector2.ZERO
	var last := -2
	var caption := "Avg. %.2f gold   ·   %d units sold" % [float(gold)/units,units]
	for p in data.points:
		var price: float = float(p.gold)/p.units
		var pos := Vector2(PLOT.position.x+(p.index+.5)*width,PLOT.end.y-92*(price-low)/(high-low))
		var height: float = 42.0*p.units/peak
		draw_rect(Rect2(pos.x-.32*width,PLOT.end.y-height,width*.64,height),Color("6dada49c"))
		if last+1==p.index: draw_line(previous,pos,RpgStyle.GOLD,2,true)
		draw_circle(pos,4,RpgStyle.GOLD,true,-1,true)
		if hover==p.index:
			draw_circle(pos,7,Color.WHITE,false,1.5,true)
			var stamp := Time.get_datetime_string_from_unix_time(data.start+data.step*p.index,true)
			caption = "%s UTC   ·   %.2f gold   ·   %d sold" % [stamp.substr(5,11),price,p.units]
		previous = pos
		last = p.index
	_text(88,182,"24h ago" if days==1 else "%dd ago" % days,RpgStyle.MUTED)
	_text(360,182,"Now",RpgStyle.MUTED)
	_text(5,209,caption,RpgStyle.GOLD)
