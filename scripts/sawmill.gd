extends "res://scripts/workshop_mesh.gd"

func _log(x: float, y: float, z: float, length: float, diameter: float) -> void:
	var along := Vector3(0,0,PI/2)
	_piece(Vector3(x,y,z),Vector3(diameter,length,diameter),DARK,along,true)
	for side in [-1,1]:
		for i in 3:
			var width := diameter*(.88-i*.29)
			_piece(Vector3(x+side*(length*.5+.003*i),y,z),Vector3(width,.009,width),PINE if i==1 else END,along,true)

func _wheel(body: Node3D, at: Vector3, r: float, saw: bool, speed: float) -> void:
	# Build the rotor in isolation so frame pieces never join the rotating mesh.
	var frame := batch
	batch = SurfaceTool.new()
	batch.begin(Mesh.PRIMITIVE_TRIANGLES)
	var axial := Vector3(PI/2,0,0)
	var teeth := 26 if saw else 18
	if saw:
		_piece(Vector3.ZERO,Vector3(1.86*r,.047,1.86*r),"8795a7",axial,true)
	else:
		for i in 4:
			_piece(Vector3.ZERO,Vector3(r*1.72,.067,.08),BRASS,Vector3(0,0,i*PI/4))
	for i in teeth:
		var angle := TAU*i/teeth
		var point := Vector3(cos(angle),sin(angle),0)*r
		if not saw:
			_piece(point*.82,Vector3(.1,.31*r,.09),IRON,Vector3(0,0,angle))
		_piece(point*.94,Vector3(.24*r,.155*r,.055 if saw else .08),EDGE if saw else BRASS,Vector3(0,0,angle+(.55 if saw else 0.)))
	_piece(Vector3.ZERO,Vector3(.21,.14,.21),IRON,axial,true)
	_piece(Vector3.ZERO,Vector3(.11,.18,.11),BRASS,axial,true)
	var rotor := _finish(body,at,"Blade" if saw else "DriveGear")
	batch = frame
	rotor.create_tween().set_loops().tween_property(rotor,"rotation:z",TAU*signf(speed),absf(speed)).as_relative()

func build(body: StaticBody3D, level: int) -> void:
	var rich := level==3
	var width := 1.65+.38*level
	var half := width*.5-.16
	var trim := BRASS if rich else IRON
	for side in [-1,1]:
		var x: float = side*half
		for z in [-.4,.4]:
			_piece(Vector3(x,.43,z),Vector3(.17,.86,.17),OAK)
			_piece(Vector3(x,.095,z),Vector3(.23,.18,.23),IRON)
			_piece(Vector3(x,.68,z),Vector3(.19,.07,.19),trim)
		_piece(Vector3(x-side*.23,.47,.4),Vector3(.11,.64,.12),PINE,Vector3(0,0,side*.8))
		_piece(Vector3(0,.27,side*.38),Vector3(width-.24,.13,.11),DARK)
	for i in 6:
		_piece(Vector3(0,.86,i*.19-.475),Vector3(width,.14,.18),PINE if i%2 else OAK)
	_log(-.18,1.055,-.09,width-.51,.29)
	for i in 3:
		_log(.05,.4+i*.045,-.21+i*.21,width-.48,.19)
	_piece(Vector3(0,.78,.55),Vector3(width,.14,.09),trim)
	_piece(Vector3(.17,.9,.36),Vector3(.17,.42,.4),IRON)
	for i in 7:
		_piece(Vector3((i-3)*width*.137,.78,.61),Vector3(.048,.03,.048),BRASS if rich else EDGE,Vector3(PI/2,0,0),true)
	# End grain of short billets stacked below the feed bed.
	for i in 4:
		var x := half-.29-(i%2)*.24
		var y := .45+floorf(i*.5)*.216
		_piece(Vector3(x,y,.23),Vector3(.222,.77,.222),OAK,Vector3(PI/2,0,0),true)
		_piece(Vector3(x,y,.62),Vector3(.187,.012,.187),END,Vector3(PI/2,0,0),true)
		_piece(Vector3(x,y,.63),Vector3(.083,.012,.083),PINE,Vector3(PI/2,0,0),true)
	_wheel(body,Vector3(.17,1.03,.236),.31+.048*level,true,-2.9/level)
	if level==1:
		_piece(Vector3(.17,1.03,.54),Vector3(.47,.055,.06),IRON)
		_piece(Vector3(.39,1.03,.64),Vector3(.074,.21,.074),PINE,Vector3(PI/2,0,0),true)
		_finish(body,Vector3.ZERO,"HandMill")
		return
	for side in [-1,1]:
		var x: float = side*half
		_piece(Vector3(x,1.36,-.45),Vector3(.16,1.97,.16),DARK)
		_piece(Vector3(x,1.94,-.09),Vector3(.13,.96,.13),OAK,Vector3(.84,0,0))
		_piece(Vector3(x,2.24,0),Vector3(.17,.16,1.46),PINE)
		_piece(Vector3(x,1.51,-.45),Vector3(.19,.14,.19),trim)
		for j in 3:
			var tiles := 8+level
			var step := (width+.31)/tiles
			for i in tiles:
				var tint := ["176969","247875","1a575f"] if rich else ["a4422b","b35134","843528"]
				var center := Vector3((i-(tiles-1)*.5)*step,2.58-j*.145,side*(.14+j*.278))
				_piece(center,Vector3(step-.008,.095,.34),tint[(i*5+j*7+i*j)%3],Vector3(side*.48,0,0))
		_piece(Vector3(0,2.21,side*.81),Vector3(width+.38,.12,.1),trim)
	_piece(Vector3(0,2.68,0),Vector3(width+.38,.11,.14),trim)
	# Leather drive belt and pulley, inset behind the flywheel.
	for y in [.67,.91]:
		_piece(Vector3(-half*.42,y,.62),Vector3(half,.041,.045),DARK,Vector3(0,0,.24))
	_piece(Vector3(.17,1.03,.62),Vector3(.28,.11,.28),trim,Vector3(PI/2,0,0),true)
	_piece(Vector3(.17,1.03,.7),Vector3(.13,.08,.13),EDGE,Vector3(PI/2,0,0),true)
	_wheel(body,Vector3(-half+.16,.7,.64),.425,false,5.)
	for i in 5:
		_piece(Vector3(half-.28,.99+i*.084,.31),Vector3(.68,.078,.28),END if i%2 else PINE)
	if rich:
		for i in 5:
			_piece(Vector3(half-.28,.99+i*.084,.46),Vector3(.47,.026,.022),BRASS)
		# Brass feed rollers, guide posts and a pressure dial.
		for i in 7:
			_piece(Vector3((i-3)*.22,.954,-.23),Vector3(.13,.47,.13),BRASS,Vector3(PI/2,0,0),true)
		for x in [-.73,.79]:
			_piece(Vector3(x,1.33,-.36),Vector3(.12,.82,.12),BRASS,Vector3.ZERO,true)
		_piece(Vector3(0,1.72,-.36),Vector3(1.67,.17,.22),JADE)
		_piece(Vector3(0,1.72,-.15),Vector3(.48,.28,.48),BRASS,Vector3(PI/2,0,0),true)
		_piece(Vector3(0,1.72,.005),Vector3(.38,.05,.38),"ffe7b0",Vector3(PI/2,0,0),true)
		_piece(Vector3(.04,1.77,.04),Vector3(.03,.19,.02),"ad2010",Vector3(0,0,-.63))
		_wheel(body,Vector3(-half+.83,.59,.65),.25,false,-2.95)
		for side in [-1,1]:
			var x: float = side*(half+.07)
			_piece(Vector3(x,1.85,-.45),Vector3(.25,2.22,.25),IRON,Vector3.ZERO,true)
			for y in [1.32,1.78,2.83,2.97]:
				_piece(Vector3(x,y,-.45),Vector3(.31,.09,.31),BRASS,Vector3.ZERO,true)
			_piece(Vector3(x,1.92,.59),Vector3(.19,.36,.19),"ffab33")
			for y in [1.72,2.12]:
				_piece(Vector3(x,y,.59),Vector3(.25,.075,.25),BRASS)
		_piece(Vector3(0,2.27,.87),Vector3(.45,.45,.1),BRASS,Vector3(0,0,PI/4))
		_piece(Vector3(0,2.27,.94),Vector3(.32,.32,.07),JADE,Vector3(0,0,PI/4))
		for i in [-1,0,1]:
			_piece(Vector3(i*.09,2.27,.99),Vector3(.038,.19,.04),END)
	_finish(body,Vector3.ZERO,"Workshop")
