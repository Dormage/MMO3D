shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, fog_disabled;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
uniform bool cloud;
uniform vec4 tint : source_color;
varying vec3 world;
void vertex(){
	world = (MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;
	if (!cloud) VERTEX.y += 0.19*sin(world.x*0.68+TIME*0.45)+0.12*cos(world.z+TIME*0.29);
}
void fragment(){
	float r = length(UV-0.5)*2.0;
	if (cloud) {
		vec2 uv = world.xz*0.008 - TIME*vec2(0.005,0.0016);
		vec2 a = texture(vapor,uv).rg;
		vec2 b = texture(vapor,uv*2.7+TIME*vec2(0.005,-0.002)).rg;
		vec2 bank = mix(a,b,0.29);
		float light = clamp(0.92*bank.x+0.48*(bank.y-0.5),0.0,1.0);
		ALBEDO = mix(vec3(0.19,0.31,0.59),vec3(1.0,0.94,1.0),light);
		ALPHA = (1.0-smoothstep(0.62,1.0,r))*smoothstep(0.18,0.62,bank.x)*0.95;
	} else {
		vec2 uv = world.xz*vec2(0.045,0.084);
		float f = texture(vapor,uv-TIME*vec2(0.019,0.003)).r;
		float g = texture(vapor,uv.yx*1.6+TIME*vec2(0.007,-0.013)).r;
		float mask = smoothstep(0.12,0.46,r)*(1.0-smoothstep(0.59,1.0,r));
		ALBEDO = tint.rgb;
		ALPHA = mask*0.31*smoothstep(0.25,0.79,mix(f,g,0.32))*(1.0-smoothstep(31.0,44.0,-VERTEX.z));
	}
}
