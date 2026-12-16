shader_type spatial;
render_mode cull_disabled,specular_disabled;
uniform sampler2D field : filter_linear_mipmap,repeat_disable;
uniform sampler2D detail : source_color,filter_linear_mipmap,repeat_enable;
varying vec3 w;
void vertex(){ w=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz; }
void fragment(){
	vec2 p=w.xz;
	vec3 f=texture(field,p/256.0+0.5).rgb;
	float grit=texture(detail,p*0.32).r;
	float moss=texture(detail,p.yx*0.075).g;
	float cover=smoothstep(0.25,0.77,f.b*0.8+moss*0.43);
	vec3 turf=mix(vec3(0.174,0.204,0.126),vec3(0.104,0.181,0.137),cover);
	turf=mix(turf,vec3(0.237,0.252,0.141),smoothstep(0.58,0.86,f.b+grit*0.26));
	vec3 silt=mix(vec3(0.32,0.24,0.15),vec3(0.18,0.14,0.12),smoothstep(0.6,0.98,f.g));
	turf=mix(turf,silt,smoothstep(0.25,0.92,f.g+(grit-0.4)*0.34));
	float path=smoothstep(0.29,0.93,f.r+0.33*(grit-0.45)+0.4*(f.b-0.5));
	vec3 clay=mix(vec3(0.28,0.157,0.092),vec3(0.366,0.26,0.172),f.b);
	// Broken patches of peat and fine gravel interrupt the broad painted masks.
	float chips=texture(detail,(p+vec2(moss,grit)*.14)*1.75).r;
	float damp=smoothstep(.33,.86,f.g+.25*(moss-.5));
	vec3 soil=mix(turf,clay,path)*(0.46+grit*0.68+moss*0.15);
	soil*=mix(vec3(1.0),vec3(.68,.84,.83),damp);
	ALBEDO=soil*(.78+.48*chips)+vec3(.106,.09,.056)*smoothstep(.65,.94,chips)*path;
	ROUGHNESS=0.94-f.g*0.32;
}
