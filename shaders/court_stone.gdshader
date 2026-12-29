shader_type spatial;
// Eclipse Court masonry. The three settings share one model; the uniforms age the stone differently.
uniform sampler2D stone : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D relief : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 base : source_color = vec3(.5);
uniform vec3 tint : source_color = vec3(1.0);
uniform vec3 flame : source_color = vec3(1.0,.55,.2);
uniform vec3 growth : source_color = vec3(.25,.36,.12); // moss, sand or frost
uniform float cover = 0.0;
uniform float ripple = 0.0;
uniform float polish = 0.0;
uniform float metal = 0.0;
uniform bool paving = false;
varying vec3 spot;
varying vec3 face;

void vertex() {
	spot = (MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;
	face = MODEL_NORMAL_MATRIX*NORMAL;
}

float roll(vec2 p) { return fract(sin(dot(p,vec2(41.31,289.17)))*43758.5453); }

// The braziers mirror across both axes, so three distances light the whole court.
float embers(vec3 p, vec3 n) {
	vec3 q = vec3(abs(p.x),p.y,abs(p.z));
	vec3 m = n*vec3(p.x<0.0?-1.0:1.0,1.0,p.z<0.0?-1.0:1.0);
	float sum = 0.0;
	vec3 at[3] = {vec3(10.8,2.9,23.7),vec3(23.7,2.9,8.0),vec3(21.6,5.9,21.6)};
	for (int i=0;i<3;i++) {
		vec3 d = at[i]-q;
		float r = length(d);
		float fall = max(0.0,1.0-r/8.5);
		sum += fall*fall*(.35+.65*max(0.0,dot(m,d/r)));
	}
	return sum;
}

void fragment() {
	vec3 n = normalize(face);
	bool flat_top = abs(n.y)>.6;
	// Upright faces run their courses along the wall, whichever way it is turned.
	vec3 along = flat_top?vec3(1.0,0.0,0.0):normalize(vec3(n.z,0.0,-n.x)+vec3(1e-4,0.0,0.0));
	vec3 up = flat_top?vec3(0.0,0.0,-1.0):vec3(0.0,1.0,0.0);
	vec2 p = vec2(dot(spot,along),dot(spot,up));
	float shade = 1.0;
	float joint = 1.0;
	vec2 lie = vec2(0.0);
	mat2 turn = mat2(1.0);
	if (paving) {
		// Same flagstones as art/eclipse_court/arena.py: 2 by 1.5625 metres, alternate rows shifted.
		float row = floor((25.0-spot.z)/1.5625);
		float shift = mod(row,2.0);
		vec2 cell = vec2(floor((spot.x+26.0-shift)*.5),row);
		vec2 uv = vec2(fract((spot.x+26.0-shift)*.5),fract((25.0-spot.z)/1.5625));
		vec2 edge = min(uv,1.0-uv)*vec2(2.0,1.5625);
		joint = min(edge.x,edge.y);
		float h = roll(cell);
		shade = .84+.32*h;
		// Every stone is cut from its own part of the block, and none sits quite level.
		float a = floor(h*4.0)*1.5707963+(h-.5)*.3;
		turn = mat2(vec2(cos(a),sin(a)),vec2(-sin(a),cos(a)));
		p = turn*p+vec2(h*17.0,roll(cell+7.3)*17.0);
		lie = (vec2(roll(cell+1.7),roll(cell+4.1))-.5)*.05;
	}
	vec3 near_tex = texture(stone,p*.27).rgb;
	vec3 fine = texture(stone,p*.83+.37).rgb;
	vec3 wide = texture(stone,spot.xz*.043+spot.y*.03).rgb;
	vec2 bump = (texture(relief,p*.27).xy*2.0-1.0)+(texture(relief,p*.83+.37).xy*2.0-1.0)*.6;
	if (paving) bump = bump*turn;
	float soft = metal>.0?.25:1.0;
	vec3 rock = base*tint*shade;
	rock *= mix(1.0,(.66+.4*near_tex.r+.28*fine.r)*(.84+.32*wide.b),soft);
	rock *= 1.0-near_tex.g*.62*soft;
	rock = mix(rock,rock*vec3(1.13,1.0,.84),(near_tex.b-.4)*soft);
	if (paving) {
		float chip = joint-fine.r*.05-near_tex.g*.06;
		rock *= mix(.5,1.0,smoothstep(-.02,.045,chip));
		rock *= 1.0+.24*smoothstep(.03,.06,chip)*(1.0-smoothstep(.07,.16,chip));
		rock *= .84+.16*smoothstep(.0,.42,joint+near_tex.r*.12);
	} else if (!flat_top) {
		// Grime climbs from the floor and rain streaks fall from the coping.
		float streak = texture(stone,vec2(p.x*.31,p.y*.035)).b;
		rock *= mix(.52,1.0,smoothstep(-.1,1.1,spot.y+near_tex.r*.6));
		rock *= .8+.4*streak;
	}
	float wall_foot = max(max(abs(spot.x),abs(spot.z)),(abs(spot.x)+abs(spot.z))*.7071-5.4);
	float hug = paving?smoothstep(17.0,25.2,wall_foot):0.0;
	float seat = paving?(1.0-smoothstep(.0,.3,joint))*.34:(flat_top?.05:.2*(1.0-smoothstep(.0,1.5,spot.y)));
	float grown = cover*smoothstep(.62,.8,wide.b*.62+near_tex.r*.2+seat+hug*.24+(cover-1.0)*.2);
	if (metal>.0) grown *= .12;
	float wave = sin((spot.z*.92+spot.x*.38+wide.b*7.0)*5.4)*ripple*grown;
	rock = mix(rock,growth*(.66+.56*fine.r+wave*.1),grown*.93);
	bump *= mix(1.0,.42,grown)*soft;
	vec3 lifted = normalize(n+along*(bump.x*.62+lie.x)+up*(bump.y*.62+lie.y+wave*.13));
	NORMAL = normalize((VIEW_MATRIX*vec4(lifted,0.0)).xyz);
	float flicker = .93+.07*sin(TIME*7.3+sin(TIME*4.1)*2.0);
	ALBEDO = rock;
	EMISSION = rock*flame*embers(spot,lifted)*2.6*flicker;
	METALLIC = metal;
	ROUGHNESS = clamp(mix(.93-polish*(.3+.5*(1.0-near_tex.r)),.96,grown)-metal*.4,.2,1.0);
	SPECULAR = .32;
}
