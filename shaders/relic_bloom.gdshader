shader_type spatial;
render_mode cull_disabled, unshaded, blend_add, depth_draw_never;
#include "res://shaders/relic_motion.gdshaderinc"
varying float flicker;

void vertex() {
	flicker = 0.62 + 0.38 * sin(clock*2.7 + abs(VERTEX.x)*4.0 - VERTEX.y);
	vec3 pivot = stroke_position(VERTEX);
	vec3 view = (MODELVIEW_MATRIX * vec4(pivot,1.0)).xyz;
	view.xy += (UV*2.0-1.0) * UV2.x * length(MODEL_MATRIX[0].xyz);
	view.z += min(0.23,UV2.x*0.52);
	POSITION = relic_clip(PROJECTION_MATRIX * vec4(view,1.0), CAMERA_VISIBLE_LAYERS);
}

void fragment() {
	vec2 p = abs(UV*2.0 - 1.0);
	float r = length(p);
	float halo = pow(max(1.0-r,0.0),3.);
	float rays = pow(max(1.0-p.x*p.y*52.0,0.),4.) * max(0.,1.0-r);
	ALBEDO = COLOR.rgb + vec3(rays*UV2.y*0.4);
	ALPHA = (halo * (0.32 + UV2.y*.35) + rays * UV2.y) * flicker;
	#ifdef STEALTH
	ALPHA = 0.;
	#endif
}
