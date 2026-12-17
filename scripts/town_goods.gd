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
const SAWMILL := {
	"gold":5,"input":"wood_log","first":109,"name":"Sawmill","action":"mill_wood","result":"millYield",
	"outputs":["scavenged_wood","seasoned_wood","treated_wood","densified_wood","tempered_wood","primordial_wood"],
}
const FURNACE := {
	"gold":7,"input":"ore","first":112,"name":"Smelter","action":"smelt_ore","result":"metalYield",
	"outputs":["slag_metal","smelted_metal","purified_metal","annealed_metal","tempered_metal","primordial_metal"]
}
const ESSENCE := {
	"gold":10,"input":"knowledge_essence","first":115,"name":"Essence Refiner","action":"refine_essence","result":"essenceYield",
	"outputs":["knowledge_dust","knowledge_fragment","knowledge_shard","knowledge_core","ancient_knowledge","primordial_knowledge"]
}
# Shared independent rolls, in ascending material tier. Exported to Java.
const REFINING := {
	"duration_ms":2000,
	"amounts":[2,1,1,1,1,1],
	"chances":[[70,45,25,12,5,1.5],[53,48,31,16,7,2.5],[34,51,38,22,10,4]]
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
const RECIPES := {
	"pickaxe_t2":{"key": "pickaxe", "tier": 2, "cost": {"ore": 4, "wood_log": 2}},
	"pickaxe_t3":{"key": "pickaxe", "tier": 3, "cost": {"ore": 6, "wood_log": 3}},
	"pickaxe_t4":{"key": "pickaxe", "tier": 4, "cost": {"ore": 8, "wood_log": 4}},
	"pickaxe_t5":{"key": "pickaxe", "tier": 5, "cost": {"ore": 10, "wood_log": 5}},
	"pickaxe_t6":{"key": "pickaxe", "tier": 6, "cost": {"ore": 12, "wood_log": 6}},
	"woodcutting_axe_t2":{"key": "woodcutting_axe", "tier": 2, "cost": {"ore": 2, "wood_log": 4}},
	"woodcutting_axe_t3":{"key": "woodcutting_axe", "tier": 3, "cost": {"ore": 3, "wood_log": 6}},
	"woodcutting_axe_t4":{"key": "woodcutting_axe", "tier": 4, "cost": {"ore": 4, "wood_log": 8}},
	"woodcutting_axe_t5":{"key": "woodcutting_axe", "tier": 5, "cost": {"ore": 5, "wood_log": 10}},
	"woodcutting_axe_t6":{"key": "woodcutting_axe", "tier": 6, "cost": {"ore": 6, "wood_log": 12}},
	"gloves":{"key":"gloves","tier":2,"cost":{"straight_guard":2,"razor_fang":1}},
	"ring":{"key":"mossbound_ring","tier":3,"cost":{"straight_guard":3,"razor_fang":2}},
	"cape":{"key":"cape","tier":5,"cost":{"longblade_spine":2,"razor_fang":3}},
}
const REFINE := {
	"spine":{"key":"longblade_spine","tier":1,"cost":{"straight_guard":3}}
}

static func value(item: Dictionary) -> int:
	match item.key:
		"straight_guard": return 2
		"razor_fang": return 4
		"longblade_spine": return 6
	return 5*item.tier

static func count(slots: Dictionary, key: String) -> int:
	var total := 0
	for id in slots:
		if id.is_valid_int() and slots[id].key == key and slots[id].tier == 1:
			total += slots[id].count
	return total

static func consume(slots: Dictionary, cost: Dictionary) -> bool:
	for key in cost:
		var left: int = cost[key]
		for src in slots.keys():
			var item: Dictionary = slots[src]
			if not src.is_valid_int() or item.key != key or item.tier != 1:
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
