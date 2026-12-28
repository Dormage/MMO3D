extends "res://tests/veilbloom_stage.gd"
## Any monster on ground like its own map. Same keys and options as the Veilbloom
## stage, plus K for its stronger attack (or --second) and N / B for the next and
## previous monster.
##
##   godot --path . res://tests/monster_stage.tscn -- --species=khepra
const GROUNDS := {
	"cave2":["23262f",.42],"desert":["7d5128",.6],"island":["2f5a46",.55],"graveyard":["34383f",.5],
	"wetlands":["35452f",.5],"ruins2":["4a4a44",.55],"sobioor":["5a4630",.55],"pines":["33502f",.55]}
var order: Array[String] = []
var stats: Dictionary

func _init() -> void:
	stats = JSON.parse_string(FileAccess.get_file_as_string("res://data/combat/monsters.json"))
	for key: String in stats:
		if stats[key].skill and FileAccess.file_exists("res://scripts/moves/"+key+".gd"):
			order.append(key)
	pick(option("species","khepra"))

func pick(key: String) -> void:
	species = key
	for map: String in GROUNDS:
		var file := "res://data/"+map+"_monsters.json"
		for row in JSON.parse_string(FileAccess.get_file_as_string(file)).actors:
			if row.key == key:
				roster = file
				ground = Color(GROUNDS[map][0])
				daylight = GROUNDS[map][1]
	windup = stats[key].windup_ms*.1
	second_skill = stats[key].skill
	distance = "5" if stats[key].reach > 4. else str(maxf(1.7,stats[key].reach))

func start() -> void:
	if OS.get_cmdline_user_args().has("--second") and clock == 0.:
		skill = second_skill
	super()

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode in [KEY_N,KEY_B] and order:
		pick(order[posmod(order.find(species)+(1 if event.keycode == KEY_N else -1),order.size())])
		actor.queue_free()
		spawn()
		target.position.z = float(distance)
		skill = ""
		clip = "attack"
		start()
		return
	super(event)
