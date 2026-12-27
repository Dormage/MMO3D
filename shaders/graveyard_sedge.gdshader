shader_type spatial;
render_mode cull_disabled, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
void vertex(){
	vec3 p=MODEL_MATRIX[3].xyz;
	VERTEX.x+=VERTEX.y*0.24*(.81*breeze(p.xz,TIME)+.25*sin(TIME*3.+p.x+p.z));
	COLOR=vec4(mix(vec3(0.08,0.32,0.24),vec3(0.39,0.21,0.15),INSTANCE_CUSTOM.x)*(0.4+VERTEX.y*1.8),1.0);
}
void fragment(){
	NORMAL=(VIEW_MATRIX*vec4(0.0,1.0,0.0,0.0)).xyz;
	ALBEDO=COLOR.rgb*.79;
	EMISSION=COLOR.rgb*.49+vec3(.04,.081,.099);
}
