shader_type spatial;
render_mode unshaded, cull_front, depth_draw_opaque, fog_disabled;

uniform vec4 tint : source_color = vec4(0.92, 0.38, 0.33, 1.0);
// Thickness as a share of the screen height, so it reads the same at any zoom
// and on models of any import scale.
uniform float width = 0.002;
// Metres away from the camera. Keeps the dark edge behind the bright one.
uniform float behind = 0.0;

void vertex() {
	vec3 at = (MODELVIEW_MATRIX*vec4(VERTEX,1.0)).xyz;
	vec2 out_dir = (MODELVIEW_MATRIX*vec4(NORMAL,0.0)).xy;
	float size = length(out_dir);
	if (size > 0.0) {
		at.xy += out_dir/size*width*2.0*-at.z/abs(PROJECTION_MATRIX[1][1]);
	}
	at += normalize(at)*behind;
	POSITION = PROJECTION_MATRIX*vec4(at,1.0);
}

void fragment() {
	ALBEDO = tint.rgb;
}
