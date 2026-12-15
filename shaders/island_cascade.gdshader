shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform sampler2D field : filter_linear_mipmap, repeat_enable;
void fragment() {
	float streak = texture(field, vec2(UV.x*0.68, UV.y*0.24-TIME*0.14)).b;
	float spray = texture(field, vec2(UV.x*0.22, UV.y*0.83-TIME*0.26)).b;
	float foam = smoothstep(0.52,0.68,streak*0.7+spray*0.3);
	vec3 water = mix(vec3(0.043,0.19,0.34),vec3(0.09,0.63,0.74),smoothstep(0.0,0.23,UV.y));
	ALBEDO = mix(water,vec3(0.82,1.0,1.0),foam*0.85);
	ALPHA = (1.0-smoothstep(0.51,1.0,UV.y+0.32*(spray-0.5)))*smoothstep(0.0,0.06,min(UV.x,1.0-UV.x));
}
