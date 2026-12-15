shader_type spatial;
render_mode cull_disabled, specular_disabled;
void vertex(){
	vec3 p=MODEL_MATRIX[3].xyz;
	VERTEX.x+=VERTEX.y*0.24*sin(TIME*1.7+p.x+p.z*0.6);
	COLOR=vec4(mix(vec3(0.19,0.39,0.24),vec3(0.52,0.39,0.21),INSTANCE_CUSTOM.x)*(0.4+VERTEX.y*1.8),1.0);
}
void fragment(){
	NORMAL=(VIEW_MATRIX*vec4(0.0,1.0,0.0,0.0)).xyz;
	ALBEDO=COLOR.rgb;
}
