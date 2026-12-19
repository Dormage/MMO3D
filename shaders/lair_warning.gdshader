shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;

// A fixed danger boundary plus a moving inner front. Local +Z faces the victim.
uniform vec3 tint : source_color;
uniform float edge_cos;
uniform float progress;

void fragment() {
	vec2 p = UV*2.0-1.0;
	float r = length(p);
	float facing = p.y/max(0.001,r);
	float arc = smoothstep(edge_cos-0.01,edge_cos+0.01,facing);
	float edge = 1.0-smoothstep(0.0,0.017,abs(r-0.98));
	float seam = 1.0-smoothstep(0.0,0.015,abs(facing-edge_cos));
	float front = 1.0-smoothstep(0.0,0.05,abs(r-progress));
	float cracks = pow(abs(sin(atan(p.y,p.x+0.0001)*13.0+sin(r*26.0)*0.45)),22.0);
	float flash = smoothstep(0.82,1.0,progress);
	ALBEDO = mix(tint,vec3(1.0,0.77,0.52),flash*0.52);
	ALPHA = (1.0-smoothstep(0.99,1.0,r))*(0.6*seam+arc*(0.12+edge+0.33*front+cracks*flash*0.5));
}
