extends RefCounted
## Offline offers. IDs are stable across reordering. The UI never supplies prices or rewards.
const MARKET := 101
const BENCH := 102
const BANKER := 103
const AUCTIONEER := 104
const GUIDE := 105
const HUNTER := 106
const SMITH := 107
const PORTAL := 108
const MILL := 109
const SMELTER := 112
const EXTRACTOR := 115
const ARENA := 118
const Catalog := preload("res://scripts/item_catalog.gd")
const SAWMILL := {
	"gold":0,"input":"wood_log","first":109,"name":"Sawmill","action":"mill_wood","result":"millYield",
	"outputs":["scavenged_wood","seasoned_wood","treated_wood","densified_wood","tempered_wood","primordial_wood"],
}
const FURNACE := {
	"gold":0,"input":"ore","first":112,"name":"Smelter","action":"smelt_ore","result":"metalYield",
	"outputs":["slag_metal","smelted_metal","purified_metal","annealed_metal","tempered_metal","primordial_metal"]
}
const ESSENCE := {
	"gold":0,"input":"knowledge_essence","first":115,"name":"Essence Refiner","action":"refine_essence","result":"essenceYield",
	"outputs":["knowledge_dust","knowledge_fragment","knowledge_shard","knowledge_core","ancient_knowledge","primordial_knowledge"]
}
# Shared independent rolls, in ascending material tier. Exported to Java.
const REFINING := {
	"duration_ms":2000,
	"amounts":[2,1,1,1,1,1],
	"chances":[[70,45,25,12,5,1.5],[53,48,31,16,7,2.5],[34,51,38,22,10,4]]
}
# Seconds of work at the bench, by tier. The server holds players to it.
const CRAFTING := {
	"seconds":[2,3,4,6,8,10]
}
const SHOP_ID := "starter_blacksmith"
# First entry from content/shops.yml (definition 2001). Remaining stock is offline sample gear.
const SMITH_STOCK := {
	"guard":{"key":"straight_guard","tier":1,"price":50},
	"sword":{"key":"arming_sword","tier":1,"price":12},
	"shield":{"key":"round_shield","tier":2,"price":22},
	"helm":{"key":"leather_helmet","tier":2,"price":20},
	"leggings":{"key":"mail_leggings","tier":3,"price":38},
	"boots":{"key":"leather_boots","tier":2,"price":18},
	"axe":{"key":"waraxe","tier":2,"price":25},
	"blade":{"key":"longsword","tier":3,"price":40},
	"pick":{"key":"pickaxe","tier":1,"price":10},
	"woodaxe":{"key":"woodcutting_axe","tier":1,"price":10},
	"fire_staff":{"key":"loop_staff","tier":2,"price":20},
	"druid_staff":{"key":"s_staff","tier":2,"price":20},
	"katana":{"key":"katana","tier":2,"price":25},
	"scimitar":{"key":"scimitar","tier":2,"price":25},
	"flail":{"key":"flail","tier":2,"price":25},
	"mace":{"key":"mace","tier":2,"price":25},
	"trident":{"key":"trident","tier":2,"price":25},
	"spear":{"key":"long_spear","tier":2,"price":25},
	"scythe":{"key":"scythe","tier":2,"price":25},
	"aspis":{"key":"aspis","tier":2,"price":22},
	"kite":{"key":"kite_shield","tier":2,"price":22},
	"tower":{"key":"tower_shield","tier":2,"price":22},
	"cloth_hood":{"key":"cloth_hood","tier":2,"price":20},
	"mail_coif":{"key":"mail_coif","tier":2,"price":20},
	"plate_helmet":{"key":"plate_helmet","tier":2,"price":20},
	"cloth_robe":{"key":"cloth_robe","tier":2,"price":20},
	"leather_tunic":{"key":"leather_tunic","tier":2,"price":20},
	"mail_hauberk":{"key":"mail_hauberk","tier":2,"price":20},
	"plate_chestplate":{"key":"plate_chestplate","tier":2,"price":20},
	"cloth_pants":{"key":"cloth_pants","tier":2,"price":20},
	"leather_pants":{"key":"leather_pants","tier":2,"price":20},
	"plate_leggings":{"key":"plate_leggings","tier":2,"price":20},
	"cloth_shoes":{"key":"cloth_shoes","tier":2,"price":20},
	"mail_boots":{"key":"mail_boots","tier":2,"price":20},
	"plate_boots":{"key":"plate_boots","tier":2,"price":20}
}
const BANK_ID := "BANK_CITY_1"
const BANK_CAPACITY := 45
const REACH := 2.45
const STOCK := {
	"guard":{"key":"straight_guard","tier":1,"price":4},
	"fang":{"key":"razor_fang","tier":1,"price":6},
	"boots":{"key":"leather_boots","tier":2,"price":18},
	"ring":{"key":"hollow_moon_ring","tier":4,"price":52},
	"amulet":{"key":"stormglass_amulet","tier":5,"price":80},
	"veilstitch_amulet":{"key":"veilstitch_amulet","tier":2,"price":24},
	"verdant_amulet":{"key":"verdant_amulet","tier":2,"price":24},
	"nullstone_amulet":{"key":"nullstone_amulet","tier":2,"price":24},
	"sunward_amulet":{"key":"sunward_amulet","tier":2,"price":24},
	"brookglass_ring":{"key":"brookglass_ring","tier":2,"price":18},
	"embercoil_ring":{"key":"embercoil_ring","tier":2,"price":18},
	"starling_ring":{"key":"starling_ring","tier":2,"price":18},
	"ironroot_ring":{"key":"ironroot_ring","tier":2,"price":18},
	"gilded_moth_ring":{"key":"gilded_moth_ring","tier":2,"price":18},
	"thornsignet_ring":{"key":"thornsignet_ring","tier":2,"price":18},
	"deepdelver_ring":{"key":"deepdelver_ring","tier":2,"price":18},
	"ashen_oath_ring":{"key":"ashen_oath_ring","tier":2,"price":18},
	"mossbound_ring":{"key":"mossbound_ring","tier":2,"price":18}
}
static var RECIPES: Dictionary = _load_recipes()

static func _load_recipes() -> Dictionary:
	var recipes: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/crafting.json"))
	for offer in recipes.values():
		offer.tier = int(offer.tier)
		for key in offer.cost:
			offer.cost[key] = int(offer.cost[key])
	return recipes

static func grade(key: String) -> int:
	match key:
		"prism_shard": return 4
		"azure_scale": return 5
		"solar_thread", "primordial_shard": return 6
	for station in [SAWMILL,FURNACE,ESSENCE]:
		var index: int = station.outputs.find(key)
		if index >= 0:
			return index+1
	return 1

const REFINE := {
	"spine":{"key":"longblade_spine","tier":1,"cost":{"straight_guard":3}}
}

# Tobin sells what Qadir wants and the other way round. Nobody else takes these
# goods. `stack` is how many fit into one bag slot. The server reads the same numbers.
const SMUGGLING := {
	"stack":1,
	"price":10,
	"reward":20,
	"npcs":{
		"tobin":{"sells":"green_spice","buys":"white_powder"},
		"qadir":{"sells":"white_powder","buys":"green_spice"}
	}
}

static func contraband(key: String) -> bool:
	return SMUGGLING.npcs.values().any(func(npc): return npc.sells == key)

static func value(item: Dictionary) -> int:
	match item.key:
		"straight_guard": return 2
		"razor_fang": return 4
		"longblade_spine": return 6
	# Materials are worth something to other players, not to the blacksmith.
	return 1 if Catalog.MATERIALS.has(item.key) else 5*item.tier

static func count(slots: Dictionary, key: String) -> int:
	var total := 0
	for id in slots:
		if id.is_valid_int() and slots[id].key == key and slots[id].tier == grade(key):
			total += slots[id].count
	return total

static func consume(slots: Dictionary, cost: Dictionary) -> bool:
	for key in cost:
		var left: int = cost[key]
		for src in slots.keys():
			var item: Dictionary = slots[src]
			if not src.is_valid_int() or item.key != key or item.tier != grade(key):
				continue
			var used := mini(left,item.count)
			item.count -= used
			left -= used
			if not item.count:
				slots.erase(src)
			if not left:
				break
		if left:
			return false
	return true
