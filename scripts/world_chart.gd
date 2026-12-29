extends RefCounted
## The illustrated atlas uses the same 3200 × 2000 coordinates as the website.
## Each region projects its local ground onto the area around its painted landmark.
## Boss instances and mazes have no corresponding travel markers.
const ATLAS := preload("res://assets/ui/origins/world-map.webp")
const WORLD := Rect2(0,0,3200,2000)
const TOWN := Vector2(484,1620)
const DESERT := Vector2(2184,392)
const TILES := {
	"island":Rect2(20,22,740,490), "sobioor":Rect2(830,42,840,510),
	"desert":Rect2(DESERT-Vector2(416,270),Vector2(832,540)),
	"pines":Rect2(36,576,770,600), "ruins2":Rect2(892,566,800,540),
	"graveyard":Rect2(1740,640,788,556),
	"town":Rect2(TOWN-Vector2(400,310),Vector2(800,620)), "wetlands":Rect2(910,1260,818,600),
	"cave2":Rect2(1816,1250,788,556),
}
## Metres of ground in one tile, centred on the region's origin.
const SPAN := 252.0
const AREAS := {"ruins2":Rect2(-126,-149,252,252)}

## The ground a region's picture covers, in its own metres (x, z).
static func area(id: String) -> Rect2:
	return AREAS.get(id,Rect2(-SPAN*.5,-SPAN*.5,SPAN,SPAN))

## Where that picture lies on the world map. Empty for unlisted regions.
static func tile(id: String) -> Rect2:
	return TILES.get(id,Rect2())

static func place(id: String, x: float, z: float) -> Vector2:
	var ground := area(id)
	var spot := tile(id)
	return spot.position+(Vector2(x,z)-ground.position)/ground.size*spot.size
