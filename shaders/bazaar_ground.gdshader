shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D grain : source_color, filter_linear_mipmap, repeat_enable;
uniform vec4 tint : source_color;
uniform bool dunes;
varying vec3 w;
void vertex(){
	w = (MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;
}
void fragment(){
	vec3 stone = texture(grain,UV).rgb*tint.rgb;
	vec2 p = w.xz;
	float fleck = texture(grain,p*0.19).r;
	float cloud = texture(grain,p*0.022).r;
	if(dunes){
		float u = dot(p,vec2(4.0,9.0))+2.7*sin(p.x*0.87+p.y*0.3)+cloud*9.0+1.3*sin(p.y*1.77);
		float wave = sin(u)*(1.0-smoothstep(0.1,2.4,fwidth(u)));
		stone *= mix(vec3(0.98,0.83,0.75),vec3(1.13,1.08,0.95),cloud);
		stone *= 0.91+0.15*fleck+0.038*wave;
		NORMAL = normalize(NORMAL+(VIEW_MATRIX*vec4(0.012,0.0,0.032,0.0)).xyz*wave);
	}else{
		float dust = smoothstep(0.48,0.91,cloud*0.75+fleck*0.25);
		stone = mix(stone,vec3(0.88,0.63,0.37),dust*0.29);
	}
	// Sand blown across the disjoint path plates beyond the caravan camp.
	float shoulder = smoothstep(1.3,2.9,abs(p.x)+0.4*sin(p.y*0.71));
	float track = smoothstep(97.0,101.0,p.y)*(1.0-smoothstep(124.0,128.0,p.y));
	float road = abs(p.x-0.64*sin(p.y*0.26));
	float rut = 1.0-smoothstep(0.02,0.19,abs(road-0.93));
	vec3 drift = vec3(0.81,0.62,0.40)*(0.93+0.033*sin(8.1*p.y+sin(p.x*3.0)+sin(p.y*1.7))+0.09*fleck);
	stone = mix(stone,drift,track*shoulder*(1.0-smoothstep(8.0,11.0,road)));
	ALBEDO = stone*(1.0-0.14*rut*track);
	ROUGHNESS = 0.96;
}
