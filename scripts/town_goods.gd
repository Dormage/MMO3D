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
# What only monsters and chests drop, and the gear it is for. Tier 1 to 5 gear needs one of
# its own tier. Tier 6 gear needs a boss's Primordial Shard instead, tools need neither.
const SPECIAL := {
	"straight_guard":["arming_sword"],
	"razor_fang":["katana"],
	"longblade_spine":["longsword"],
	"crescent_fang":["scimitar"],
	"weighted_chain_link":["flail"],
	"stone_knuckle":["mace"],
	"cleaver_horn":["waraxe"],
	"triple_barb":["trident"],
	"reaper_talon":["scythe"],
	"piercing_horn":["long_spear"],
	"flexible_antler":["recurve_bow"],
	"giant_sinew":["great_bow"],
	"serpent_rod":["s_staff"],
	"looped_focus":["loop_staff"],
	"prismatic_eye":["curse_staff"],
	"bulwark_rim":["aspis","round_shield","kite_shield","tower_shield"],
	"whisper_thread":["cloth_hood","cloth_robe","cloth_pants","cloth_shoes"],
	"beast_hide":["leather_helmet","leather_tunic","leather_pants","leather_boots"],
	"chain_seed":["mail_coif","mail_hauberk","mail_leggings","mail_boots"],
	"plated_scale":["plate_helmet","plate_chestplate","plate_leggings","plate_boots"],
	"gale_feather":["cape"],
	"oath_ash":["ashen_oath_ring"],
	"brookglass_drop":["brookglass_ring"],
	"embercoil_scale":["embercoil_ring"],
	"living_moss_clasp":["mossbound_ring"],
	"starling_pinfeather":["starling_ring"],
	"ironroot_knot":["ironroot_ring"],
	"gilded_moth_wing":["gilded_moth_ring"],
	"hollow_moon_sliver":["hollow_moon_ring"],
	"thornsignet_briar":["thornsignet_ring"],
	"delver_crystal":["deepdelver_ring"],
	"sunward_sigil":["sunward_amulet"],
	"veilthread_knot":["veilstitch_amulet"],
	"stormglass_splinter":["stormglass_amulet"],
	"verdant_seed":["verdant_amulet"],
	"nullstone_chip":["nullstone_amulet"]
}
# The blacksmith sells these two tools and buys nothing.
const SMITH_STOCK := {
	"pickaxe":{"key":"pickaxe","tier":1,"price":100},
	"woodcutting_axe":{"key":"woodcutting_axe","tier":1,"price":100}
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
	# Materials are worth something to other players, not here.
	return 1 if Catalog.MATERIALS.has(item.key) else 5*item.tier

## The tier a recipe of this tier takes of a material.
static func part_tier(key: String, tier: int) -> int:
	return tier if SPECIAL.has(key) else grade(key)

static func count(slots: Dictionary, key: String, tier := grade(key)) -> int:
	var total := 0
	for id in slots:
		if id.is_valid_int() and slots[id].key == key and slots[id].tier == tier:
			total += slots[id].count
	return total

static func consume(slots: Dictionary, cost: Dictionary, tier := 1) -> bool:
	for key in cost:
		var grade_wanted := part_tier(key,tier)
		var left: int = cost[key]
		for src in slots.keys():
			var item: Dictionary = slots[src]
			if not src.is_valid_int() or item.key != key or item.tier != grade_wanted:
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
