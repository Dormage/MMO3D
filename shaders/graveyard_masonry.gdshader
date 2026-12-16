shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D stone : source_color,repeat_enable,filter_linear_mipmap;
uniform vec4 hue : source_color;
varying vec3 w;
void vertex(){ w=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz; }
void fragment(){
	vec3 n=abs((INV_VIEW_MATRIX*vec4(NORMAL,0.0)).xyz);
	vec2 p=n.y>0.68?w.xz:vec2(n.x>n.z?w.z:w.x,w.y);
	vec3 grit=texture(stone,p*0.34).rgb;
	vec2 tile=p*vec2(1.16,2.52)+grit.r*0.035;
	tile.x+=0.5*mod(floor(tile.y),2.0);
	vec2 edge=abs(fract(tile)-0.5);
	float mortar=smoothstep(0.39,0.51,max(edge.x,edge.y));
	float shade=fract(sin(dot(floor(tile),vec2(23.23,71.19)))*8452.32);
	vec3 col=hue.rgb*(vec3(0.27)+grit*0.52)*(0.72+0.38*shade);
	float stain=1.0-smoothstep(.15,2.1,w.y+grit.g*.74);
	vec3 weathered=mix(col,col*vec3(.52,.79,.64),stain);
	ALBEDO=weathered*(1.0-0.44*mortar);
	ROUGHNESS=0.9;
}
