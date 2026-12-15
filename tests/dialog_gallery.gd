extends CanvasLayer
## Run this scene with F6 to try menu transitions without a connected world.
const PAGES := {
	"market": ["Black Market", "Keep your voice down, traveler. Are you here to buy, or have you brought me something worth my gold?", [
		{"id":11,"text":"Browse wares","page":"buy"},
		{"id":12,"text":"Sell items","page":"sell"},
		{"id":13,"text":"Leave","page":""}]],
	"buy": ["Browse wares", "The last caravan brought a moonstone ring and a fine leather tunic.", [
		{"id":1,"text":"Moonstone ring  ·  90 gold","disabled":true},
		{"id":2,"text":"Leather tunic  ·  45 gold","disabled":true},
		{"id":3,"text":"Back","page":"market"}]],
	"sell": ["Sell items", "I pay well for dragon scales. Bring me one when the market opens.", [
		{"id":1,"text":"Back","page":"market"}]],
	"bench": ["Crafting Bench", "The forge is hot and the tools are ready. What will you make?", [
		{"id":1,"text":"Craft equipment","page":"craft"},
		{"id":2,"text":"Refine materials","page":"refine"},
		{"id":3,"text":"Leave","page":""}]],
	"craft": ["Craft equipment", "A pattern for a leather cap lies on the bench.", [
		{"id":1,"text":"Leather cap  ·  Requires 3 hides","disabled":true},
		{"id":2,"text":"Back","page":"bench"}]],
	"refine": ["Refine materials", "The crucible is empty.", [
		{"id":1,"text":"Iron ingot  ·  Requires 2 iron ore","disabled":true},
		{"id":2,"text":"Back","page":"bench"}]]
}
var dialog := preload("res://scripts/rpg_dialog.gd").new()
var page: String

func _ready() -> void:
	var center := CenterContainer.new()
	add_child(center)
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var list := VBoxContainer.new()
	center.add_child(list)
	for key in ["market","bench"]:
		var button := Button.new()
		list.add_child(button)
		button.text = PAGES[key][0]
		preload("res://scripts/rpg_skin.gd").gild(button)
		button.pressed.connect(open.bind(key))
	add_child(dialog)
	dialog.chosen.connect(_choice)
	open("market")

func open(key: String) -> void:
	page = key
	var data: Array = PAGES[key]
	dialog.present(data[0],data[1],data[2])

func _choice(id: int) -> void:
	for entry in PAGES[page][2]:
		if entry.id == id and entry.page != "":
			open(entry.page)
			return
