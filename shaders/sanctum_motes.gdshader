shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never;
uniform vec4 tint : source_color;
uniform float style;
varying float fade;
void vertex(){
	vec3 seed = INSTANCE_CUSTOM.xyz;
	float t = TIME*(0.095+seed.y*0.055)+seed.x;
	float h = fract(t);
	float phase = t*6.283185+seed.z*10.0;
	vec3 offset = vec3(cos(phase),h*5.5,sin(phase));
	if (style==1.0) offset = vec3(sin(phase)*1.8,h*3.0,cos(phase));
	if (style==2.0) offset.y = (1.0-h)*6.0;
	vec4 center = VIEW_MATRIX*vec4(MODEL_MATRIX[3].xyz+offset,1.0);
	fade = sin(h*3.14159)*(1.0-smoothstep(24.0,35.0,-center.z));
	POSITION = PROJECTION_MATRIX*(center+vec4(VERTEX.xy*(0.37+seed.z*0.46),0.0,0.0));
}
void fragment(){
	vec2 p = abs(UV-0.5)*2.0;
	float r = length(p);
	float core = style==0.0 ? p.x+p.y*0.58 : (style==1.0 ? r : min(p.x,p.y)*2.0+r*0.45);
	ALBEDO = tint.rgb+vec3(0.4);
	ALPHA = fade*(0.55*pow(max(0.0,1.0-r),3.0)+1.4*(1.0-smoothstep(0.05,0.27,core)));
}
