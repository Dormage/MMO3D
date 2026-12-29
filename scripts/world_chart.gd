extends RefCounted
## Where every region sits on the world map (M), in tiles. Neighbours share a
## road portal. Boss lairs and mazes are left out on purpose. tools/build_world_map.py photographs the same area of each.
const TILES := {
	"island":Vector2i(0,0),"sobioor":Vector2i(1,0),"desert":Vector2i(2,0),
	"pines":Vector2i(0,1),"ruins2":Vector2i(1,1),"graveyard":Vector2i(2,1),
	"town":Vector2i(0,2),"wetlands":Vector2i(1,2),"cave2":Vector2i(2,2),
}
## Metres of ground in one tile, centred on the region's origin.
const SPAN := 252.0
const GAP := 10.0
const AREAS := {"ruins2":Rect2(-126,-149,252,252)}
const WORLD := Rect2(0,0,3*SPAN+2*GAP,3*SPAN+2*GAP)

## The ground a region's picture covers, in its own metres (x, z).
static func area(id: String) -> Rect2:
	return AREAS.get(id,Rect2(-SPAN*.5,-SPAN*.5,SPAN,SPAN))

## Where that picture lies on the world map. Empty for unlisted regions.
static func tile(id: String) -> Rect2:
	return Rect2(Vector2(TILES[id])*(SPAN+GAP),Vector2.ONE*SPAN) if TILES.has(id) else Rect2()

static func place(id: String, x: float, z: float) -> Vector2:
	var ground := area(id)
	var spot := tile(id)
	return spot.position+(Vector2(x,z)-ground.position)/ground.size*spot.size
