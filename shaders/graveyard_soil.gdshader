shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D moor : filter_linear_mipmap,repeat_disable;
uniform sampler2D soil : source_color,filter_linear_mipmap,repeat_enable;
uniform sampler2D pavers : source_color,filter_linear_mipmap,repeat_enable;
varying vec3 w;
void vertex(){ w = (MODEL_MATRIX*vec4(VERTEX,1.0)).xyz; }
void fragment(){
	vec2 p=w.xz;
	vec3 f=texture(moor,(p+128.0)/256.0).rgb;
	vec3 grit=texture(soil,p*0.31).rgb;
	float l=dot(grit,vec3(0.33));
	float moss=smoothstep(0.34,0.68,f.g+0.38*(l-0.18));
	vec3 earth=mix(vec3(0.174,0.169,0.195),vec3(0.153,0.216,0.174),moss);
	earth=mix(earth,vec3(0.245,0.252,0.158),smoothstep(0.59,0.85,f.b)*moss);
	earth*=0.3+l*2.7;
	vec3 rock=texture(pavers,p*0.29).rgb;
	float path=smoothstep(0.22,0.85,f.r+(f.b-0.5)*0.85+(l-0.2)*0.8);
	vec3 clay=mix(vec3(0.285,0.224,0.187)*(0.4+l*2.4),rock*vec3(0.84,0.79,0.78),smoothstep(0.32,0.74,f.b));
	// Rain collects in the low ground between the cobbles.
	float pool=smoothstep(.55,.69,f.g*.49+f.b*.39+(1.0-l)*.25);
	float wet=pool*(1.0-smoothstep(.20,.49,rock.r)*path);
	vec3 soil_color=mix(earth,clay,path);
	ALBEDO=soil_color*mix(vec3(1.0),vec3(.48,.69,.84),wet);
	EMISSION=vec3(.018,.04,.063)*wet;
	ROUGHNESS=mix(.93,.32,wet);
}
