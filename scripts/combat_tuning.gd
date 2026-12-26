extends RefCounted
## Every main strength and duration of the combat feel, in one place.
## Presentation only: nothing here reaches the server or changes a cooldown.
## Preview while tuning: godot --path . res://tests/combat_feel.tscn

# --- 1. The target feels the hit ------------------------------------------
## Seconds a struck body glows, and how strongly for each kind of hit.
static var flash_time := .11
static var flash_strength := {"tick":.22,"basic":.5,"skill":.72,"crit":.95}
## A body this wide (metres, radius) only flashes this strongly. A giant going
## white on every hit is tiring to watch.
static var flash_giant := [2.2,.5]
static var flash_color := {"tick":Color("ffb37a"),"basic":Color("fff6e6"),"skill":Color("ffd08a"),"crit":Color("ffffff")}
## A hero who is hit flashes red, so it never reads as dealing damage.
static var flash_hurt := Color("ff4a33")
## Metres the visible body jumps away from the blow, and how fast it returns.
static var push := {"tick":0.,"basic":.11,"skill":.16,"crit":.20}
static var push_limit := .24
static var push_return := .05
## Upper body bend, as a multiple of the authored flinch.
static var flinch := {"tick":0.,"basic":.8,"skill":1.15,"crit":1.4}
## Sparks and droplets for each kind of hit. Low graphics halves them.
static var sparks := {"tick":2,"basic":9,"skill":17,"crit":26}
static var drops := {"tick":0,"basic":5,"skill":9,"crit":13}
static var ground_mark_time := 1.5
## Fights further from the camera focus than this only get numbers and a flash.
static var detail_range := 24.
static var view_range := 45.

# --- 2. Weapon arcs and casting -------------------------------------------
## Weapon growth in the active part of a swing.
static var weapon_swell := .22
static var charge_swell := .15
## Ribbon reach past the real tip, and the inner edge along the blade.
static var trail_reach := 1.16
static var trail_inner := .42
static var trail_time := .15
static var trail_steel := Color("e8f1ff")
## Extra horizontal turn of the torso for basic swings, in radians.
static var swing_twist := .5
static var skill_exaggeration := 1.3
## Radius of the circle that fills under a caster.
static var rune_radius := 1.12

# --- 3. Numbers, hit-stop, camera -----------------------------------------
## Points before the damage is counted. Skills and crushing blows start larger.
static var number_size := {"tick":22,"basic":34,"skill":38,"crit":43,"hurt":34,"note":27}
## Extra points per square root of the damage, up to a limit:
## 25 damage adds 8, 150 adds 20, 500 adds 36.
static var number_growth := 1.6
static var number_growth_limit := 40.
## Colour climbs with the damage. Each row is [damage, colour].
static var number_heat := [[10,Color("fffaf0")],[45,Color("ffee9c")],[110,Color("ffcf2e")],[230,Color("ff8d1f")],[450,Color("ff4d22")],[900,Color("ff3fa4")]]
## The least heat for a kind of hit, as if it had dealt this much.
static var number_heat_floor := {"basic":0,"skill":100,"crit":230}
static var number_color := {"tick":Color("f0ab62"),"hurt":Color("ff5a4c"),"note":Color("8fdcff")}
## Zoom in, burst past full size, settle. Seconds at the end of each step.
static var number_zoom := .05
static var number_burst := .12
static var number_settle := .25
## How far past full size the burst goes. Bigger damage adds up to a quarter.
static var number_pop := {"tick":1.1,"basic":1.55,"skill":1.7,"crit":1.95,"hurt":1.4,"note":1.2}
## A crushing blow beats a second time.
static var number_beat := .28
## Random spread: pixels sideways and up, and a share of the size.
static var number_scatter := Vector2(34,13)
static var number_size_scatter := .06
## Pixels per second at launch.
static var number_speed := 150.
## Hits by other players on other targets are drawn smaller and fainter.
static var bystander_number := .62
## Seconds both fighters hold their pose. Only skills stop, never basics.
static var stop_skill := .036
static var stop_crit := .06
## Metres the camera moves along a heavy blow, and its return time.
static var camera_push := .16
static var camera_return := .07
## The game has no critical hits. A blow this many times stronger than the
## attacker's recent average with the same ability is shown as one.
static var crit_ratio := 1.45

# --- Who am I attacking ----------------------------------------------------
## Only the hostile target ever wears this colour: ring, outline and arrow.
static var target_color := Color("ffd21a")
## The same colour for the ring and outline. Scene lighting washes it out.
static var target_glow := Color("ffc010")
## Outline thickness as a share of the screen height (.0035 is 4 px at 1080p).
static var target_outline := .0035
static var quiet_outline := .0015
## Arrow over the target's head, in pixels.
static var target_arrow := 30.
## Seconds the marker flashes large when the target changes.
static var target_pop := .32
## Strength left in the red rings of the other monsters fighting you.
static var bystander_ring := .55

# --- 4. Defence ------------------------------------------------------------
static var parry_time := .5
static var barrier_ripple := .42
