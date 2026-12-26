shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_add, shadows_disabled;
void fragment() {
	float u = UV.x;
	float v = UV.y;
	float ripples = sin(u*52.+v*18.)*.21+sin(u*137.-v*24.)*.13;
	float stroke = smoothstep(.13,.96,u)*(.71+ripples);
	float edge = 1.-smoothstep(.0,.046,abs(u-.944+.02*sin(v*9.)));
	ALBEDO = vec3(.24,1.,.026)*stroke+vec3(.86,1.3,.36)*edge;
	ALPHA = (1.-smoothstep(.0,1.,v))*smoothstep(.0,.4,u)*(1.-smoothstep(.97,1.,u));
}
