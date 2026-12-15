shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D fields : filter_linear_mipmap,repeat_disable;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
uniform sampler2D blocks : filter_linear_mipmap,repeat_enable;
uniform sampler2D cloud : filter_linear_mipmap,repeat_enable;
varying vec3 world;
void vertex(){world=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;}
void fragment(){
	vec2 p=world.xz;
	vec2 f=texture(cloud,p*0.047).rg;
	vec3 mask=texture(fields,0.5+(p+(f-0.5)*1.5)/410.0).rgb;
	float dirt=texture(grain,p*0.29).r;
	float patch=texture(cloud,p*0.012).r;
	float basalt=smoothstep(119.0,155.0,-p.y+patch*11.0)*smoothstep(55.0,107.0,p.x);
	float shore=1.0-smoothstep(-4.9,-2.5,world.y);
	vec3 meadow=mix(vec3(0.18,0.275,0.135),vec3(0.37,0.455,0.225),patch);
	vec3 soil=mix(vec3(0.315,0.226,0.18),meadow,smoothstep(0.06,0.92,mask.b));
	soil=mix(soil,vec3(0.145,0.21,0.18),shore);
	soil=mix(soil,vec3(0.19,0.14,0.17),basalt);
	float path=smoothstep(0.06,0.95,mask.r+0.29*(dirt-0.5));
	soil=mix(soil,vec3(0.495,0.367,0.257),path);
	float stone=texture(blocks,p*0.19).r;
	vec3 wall=mix(vec3(0.27,0.245,0.22),vec3(0.66,0.59,0.48),stone);
	soil=mix(soil,wall,smoothstep(0.1,0.85,mask.g));
	soil*=0.64+0.49*dirt+0.19*f.x;
	ALBEDO=soil;
	EMISSION=soil*0.155;
	ROUGHNESS=0.93;
}
