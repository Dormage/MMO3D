shader_type spatial;
render_mode unshaded,cull_disabled;
uniform vec4 tint : source_color;
void vertex(){
	vec3 seed = INSTANCE_CUSTOM.xyz;
	float t = TIME*(0.105+seed.x*0.06)+seed.z;
	float h = fract(t);
	float phase = t*6.283185+seed.y*15.0;
	float roll = phase*3.0;
	vec3 dir = vec3(cos(phase),0.38*sin(roll),sin(phase));
	vec3 side = vec3(-sin(phase)*cos(roll),sin(roll),cos(phase)*cos(roll));
	vec3 leaf = dir*VERTEX.x+side*VERTEX.z;
	vec3 drift = vec3(7.0*h+sin(phase),5.4*(1.0-h)+0.35*sin(phase*2.0),1.2*cos(phase));
	VERTEX = drift+leaf*(0.7+seed.z)*smoothstep(0.0,0.13,min(h,1.0-h));
	COLOR = vec4(mix(tint.rgb,vec3(1.0,0.83,0.32),seed.y*0.45)*(0.78+0.22*sin(roll)),1.0);
}
void fragment(){
	ALBEDO = COLOR.rgb;
}
