shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
uniform sampler2D vapor;
varying float strength;
varying flat float mode;
varying vec3 tint;
void vertex() {
	vec3 home = MODEL_MATRIX[3].xyz;
	float seed = INSTANCE_CUSTOM.r;
	float offset = INSTANCE_CUSTOM.g;
	mode = INSTANCE_CUSTOM.b * 4.;
	tint = COLOR.rgb;
	float wind = breeze(home.xz,TIME);
	float life = fract(seed + TIME*(.11+.084*offset));
	float spin = seed*62.83 + life*6.28;
	vec2 radius = vec2(cos(spin),sin(spin));
	vec3 center = home;
	center.xz += vec2(sin(seed*316.),cos(offset*532.))*4.;
	center.xz += (life*4.-2.+wind*.43)*vec2(1.,.46) + radius*.68;
	float size = .05+offset*.066;
	strength = smoothstep(0.,.21,life)*(1.-smoothstep(.66,1.,life));
	center.y += .21 + life*3.1;
	vec2 scale = vec2(size);
	if (mode == 1.) { // tumbling petals
		center.y = home.y+.12+3.4*(1.-life)+.21*radius.y;
		scale *= vec2(1.54,.22+.66*abs(sin(spin*2.7)));
	} else if (mode == 2.) { // windblown sand
		center.y = home.y+.26+.48*life+.14*radius.x;
		scale = vec2(4.6,1.32);
		strength *= .34;
	} else if (mode == 3.) { // embers
		center.xz += radius*life;
		scale *= vec2(.65,1.9);
	} else { // pollen / spores
		strength *= .65+.32*radius.y;
	}
	float a = mode == 2. ? -.18 : spin;
	VERTEX.xy = mat2(vec2(cos(a),sin(a)),vec2(-sin(a),cos(a))) * (VERTEX.xy * scale);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0],INV_VIEW_MATRIX[1],INV_VIEW_MATRIX[2],vec4(center,1.));
}
void fragment() {
	vec2 p = UV*2.-1.;
	float d = dot(p,p);
	float mask = 1.-smoothstep(.1,1.,d);
	if (mode == 2.) {
		float noise = texture(vapor,UV*.76+TIME*vec2(-.15,.016)).r;
		mask *= smoothstep(.16,.76,noise);
	}
	else if (mode == 1.) mask = 1.-smoothstep(.64,1.,d);
	ALBEDO = tint * (mode == 3. ? 2.1 : 1.24);
	ALPHA = strength * mask;
}
