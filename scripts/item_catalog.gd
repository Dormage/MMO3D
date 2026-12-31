extends RefCounted

const RELIC_TINT := Color("bd89ff")
const CAPACITY := 35
const ICON_DIR := "res://assets/ui/equipment/"
const SLOTS := {
	"main_hand":"Main hand", "off_hand":"Off hand", "helmet":"Head", "chest":"Body",
	"legs":"Legs", "boots":"Feet", "back":"Back", "neck":"Neck",
	"ring":"Ring I", "ring2":"Ring II"
}
const MATERIALS := {
	"venom_extractor":[2401,"Venom Extractor","venom_extractor"],
	"ore":[2201,"Iron Ore","ore"],
	"slag_metal":[2202,"Slag Metal","metal_t1"],
	"smelted_metal":[2203,"Smelted Metal","metal_t2"],
	"purified_metal":[2204,"Purified Metal","metal_t3"],
	"annealed_metal":[2205,"Annealed Metal","metal_t4"],
	"tempered_metal":[2206,"Tempered Metal","metal_t5"],
	"primordial_metal":[2207,"Primordial Metal","metal_t6"],
	"knowledge_dust":[2302,"Knowledge Dust","knowledge_t1"],
	"knowledge_fragment":[2303,"Knowledge Fragment","knowledge_t2"],
	"knowledge_shard":[2304,"Knowledge Shard","knowledge_t3"],
	"knowledge_core":[2305,"Knowledge Core","knowledge_t4"],
	"ancient_knowledge":[2306,"Ancient Knowledge","knowledge_t5"],
	"primordial_knowledge":[2307,"Primordial Knowledge","knowledge_t6"],
	"knowledge_essence":[2301,"Knowledge Essence","essence"],
	"wood_log":[2101,"Wood Log","logs"],
	"scavenged_wood":[2102,"Scavenged Wood","wood_t1"],
	"seasoned_wood":[2103,"Seasoned Wood","wood_t2"],
	"treated_wood":[2104,"Treated Wood","wood_t3"],
	"densified_wood":[2105,"Densified Wood","wood_t4"],
	"tempered_wood":[2106,"Tempered Wood","wood_t5"],
	"primordial_wood":[2107,"Primordial Wood","wood_t6"],
	"straight_guard":[2001,"Straight Guard","straight_guard"],
	"razor_fang":[2002,"Razor Fang","razor_fang"],
	"longblade_spine":[2003,"Longblade Spine","longblade_spine"],
	"prism_shard":[-101,"Prismarch Crystal","delver_crystal"],
	"azure_scale":[-102,"Azure Scale","azure_scale"],
	"solar_thread":[-103,"Seraph's Sunthread","whisper_thread"],
	"primordial_shard":[-104,"Primordial Shard","primordial_shard"],
	"green_spice":[2501,"Green Spice","green_spice"],
	"white_powder":[2502,"White Powder","white_powder"],
	"crescent_fang":[2004,"Crescent Fang","crescent_fang"],
	"weighted_chain_link":[2005,"Weighted Chain Link","weighted_chain_link"],
	"stone_knuckle":[2006,"Stone Knuckle","stone_knuckle"],
	"cleaver_horn":[2007,"Cleaver Horn","cleaver_horn"],
	"triple_barb":[2008,"Triple Barb","triple_barb"],
	"reaper_talon":[2009,"Reaper Talon","reaper_talon"],
	"piercing_horn":[2010,"Piercing Horn","piercing_horn"],
	"flexible_antler":[2011,"Flexible Antler","flexible_antler"],
	"giant_sinew":[2012,"Giant Sinew","giant_sinew"],
	"serpent_rod":[2013,"Serpent Rod","serpent_rod"],
	"looped_focus":[2014,"Looped Focus","looped_focus"],
	"prismatic_eye":[2015,"Prismatic Eye","prismatic_eye"],
	"bulwark_rim":[2016,"Bulwark Rim","bulwark_rim"],
	"whisper_thread":[2017,"Whisper Thread","whisper_thread"],
	"beast_hide":[2018,"Beast Hide","beast_hide"],
	"chain_seed":[2019,"Chain Seed","chain_seed"],
	"plated_scale":[2020,"Plated Scale","plated_scale"],
	"gale_feather":[2021,"Gale Feather","gale_feather"],
	"oath_ash":[2601,"Oath Ash","oath_ash"],
	"brookglass_drop":[2602,"Brookglass Drop","brookglass_drop"],
	"embercoil_scale":[2603,"Embercoil Scale","embercoil_scale"],
	"living_moss_clasp":[2604,"Living Moss Clasp","living_moss_clasp"],
	"starling_pinfeather":[2605,"Starling Pinfeather","starling_pinfeather"],
	"ironroot_knot":[2606,"Ironroot Knot","ironroot_knot"],
	"gilded_moth_wing":[2607,"Gilded Moth Wing","gilded_moth_wing"],
	"hollow_moon_sliver":[2608,"Hollow Moon Sliver","hollow_moon_sliver"],
	"thornsignet_briar":[2609,"Thornsignet Briar","thornsignet_briar"],
	"delver_crystal":[2610,"Delver Crystal","delver_crystal"],
	"sunward_sigil":[2611,"Sunward Sigil","sunward_sigil"],
	"veilthread_knot":[2612,"Veilthread Knot","veilthread_knot"],
	"stormglass_splinter":[2613,"Stormglass Splinter","stormglass_splinter"],
	"verdant_seed":[2614,"Verdant Seed","verdant_seed"],
	"nullstone_chip":[2615,"Nullstone Chip","nullstone_chip"]
}
const COLORS := preload("res://scripts/weapon_aura.gd").COLORS
var rows: Dictionary
## What must not happen to an item. The server sends its own list on entering the world.
var rules: Dictionary

func _init() -> void:
	rows = JSON.parse_string(FileAccess.get_file_as_string("res://data/equipment.json"))
	rules = JSON.parse_string(FileAccess.get_file_as_string("res://data/item_rules.json"))
	for key in MATERIALS:
		var data: Array = MATERIALS[key]
		rows[key] = {"slot":"", "icon":data[2]+".png", "tiers":{}}
		for t in range(1,7):
			rows[key].tiers[str(t)] = {"id":data[0],"name":data[1],"stats":{}}
	rows["cape"] = {"icon":"cape.png","slot":"back","tiers":{}}
	for t in range(1,7):
		rows["cape"].tiers[str(t)] = {"id":-200-t,"name":"Cape","stats":{}}

## `rule` is no_destroy, no_trade, no_sell or contraband.
func forbids(key: String, rule: String) -> bool:
	return rules.get(key,{}).get(rule,false)

## An auction is both a sale and a trade.
func auctionable(key: String) -> bool:
	return not forbids(key,"no_trade") and not forbids(key,"no_sell")

func row(item: Dictionary) -> Dictionary:
	return rows[item.key].tiers[str(item.tier)]

## Every texture shown so far. Without this each new page of a list read and
## unpacked its icons again.
static var icons := {}

func icon(item: Dictionary) -> Texture2D:
	if item.is_empty() or not rows[item.key].has("icon"):
		return null
	var path: String = ICON_DIR+rows[item.key].icon
	if not icons.has(path):
		icons[path] = load(path)
	return icons[path]

## Read all icons in the background, so that no page has to wait for them.
func warm_icons() -> void:
	for key in rows:
		if not rows[key].has("icon"): continue
		var path: String = ICON_DIR+rows[key].icon
		if not icons.has(path):
			ResourceLoader.load_threaded_request(path)

func title(item: Dictionary) -> String:
	return row(item).name + ("  ×%d" % item.count if item.count > 1 else "")

func target(item: Dictionary, slots: Dictionary) -> String:
	var slot: String = rows[item.key].slot
	if slot == "ring" and slots.has("ring") and not slots.has("ring2"):
		return "ring2"
	return slot

func look(slots: Dictionary) -> Dictionary:
	var worn := {}
	for id in SLOTS:
		if slots.has(id):
			worn[id] = [slots[id].key, slots[id].tier]
	return worn

static func stats(worn: Dictionary, catalog: Dictionary) -> Dictionary:
	var result := {"max_hp":200,"attack_power":10,"skill_power":10,"defense":10,"combat_speed":0,"combat_speed_percent":0,"cooldown_reduction_percent":0,
			"base_regen":0,"move_speed_percent":0,"attack_power_percent":0,"defense_percent":0}
	for pair: Array in worn.values():
		if catalog.has(pair[0]):
			var mods: Dictionary = catalog[pair[0]].tiers[str(pair[1])].stats
			for key in result:
				result[key] += int(mods.get(key,0))
	for key in ["attack_power","defense"]:
		result[key] = roundi(result[key] * (1.0 + result[key+"_percent"]*0.01))
	# The weapon's own speed counts first, then the percentages multiply it.
	result.combat_speed_percent = (100+result.combat_speed) * (100+result.combat_speed_percent) / 100 - 100
	result.erase("combat_speed")
	return result
