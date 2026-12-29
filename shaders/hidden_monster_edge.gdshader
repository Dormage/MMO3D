shader_type spatial;
// Bright red line around the hidden part. The mark and the fill already hold
// the stencil inside the body, so only the ring outside them is left.
render_mode unshaded, depth_draw_never, depth_test_inverted, cull_disabled, shadows_disabled, fog_disabled;
stencil_mode read, write, compare_not_equal, 1;

uniform vec4 tint : source_color = vec4(1.0, 0.16, 0.1, 0.95);
uniform float slack = 0.8;
// Thickness as a share of the screen height, like the target outline.
uniform float width = 0.0026;

void vertex() {
	vec3 at = (MODELVIEW_MATRIX*vec4(VERTEX,1.0)).xyz;
	at -= normalize(at)*min(slack,length(at)*0.5);
	vec2 out_dir = (MODELVIEW_MATRIX*vec4(NORMAL,0.0)).xy;
	float size = length(out_dir);
	if (size > 0.0) {
		at.xy += out_dir/size*width*2.0*-at.z/abs(PROJECTION_MATRIX[1][1]);
	}
	POSITION = PROJECTION_MATRIX*vec4(at,1.0);
}

void fragment() {
	ALBEDO = tint.rgb;
	ALPHA = tint.a;
}
