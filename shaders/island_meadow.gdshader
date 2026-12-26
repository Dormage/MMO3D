shader_type spatial;
render_mode cull_disabled, specular_disabled;
#include "res://shaders/azure_current.gdshaderinc"
uniform sampler2D fields : filter_linear_mipmap, repeat_disable;
uniform sampler2D turf : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D dust : source_color, filter_linear_mipmap, repeat_enable;
varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = world.xz;
	vec3 f = texture(fields, (p+50.0)*0.01).rgb;
	if (max(abs(p.x),abs(p.y))>48.0) {
		f=vec3(UV.x,1.-UV.y,texture(fields,p*.008+.5).b);
	}
	vec3 fleck = texture(turf, p*0.36).rgb;
	vec3 grass = texture(turf, mat2(vec2(0.103,0.071),vec2(-0.071,0.103))*p).rgb;
	vec3 soil = texture(dust, p*0.38).rgb;
	float seed = dot(fleck,vec3(0.25,0.5,0.25));
	float meadow = smoothstep(0.26,0.72,f.b+seed*0.23);
	vec3 dye = mix(vec3(0.46,0.72,0.68),vec3(0.83,0.93,0.65),meadow);
	vec3 lawn = mix(grass,fleck,0.39)*dye;
	float slope = 1.0-abs((INV_VIEW_MATRIX * vec4(NORMAL,0.0)).y);
	vec2 cliff_uv = vec2(p.x+p.y,world.y)*0.45;
	float crags = texture(dust,cliff_uv).r;
	vec3 shale = vec3(0.27,0.30,0.35)*(0.35+crags*1.1+0.2*soil.g);
	shale *= 0.9+0.1*smoothstep(0.05,0.2,fract(world.y*1.7+soil.g*0.64));
	lawn = mix(lawn,shale,smoothstep(0.09,0.38,slope + 0.06*(seed-0.45)));
	float shore = smoothstep(0.57,1.0,f.g+0.12*(seed-0.35));
	lawn = mix(lawn,vec3(0.54,0.48,0.30)*(0.56+soil.g),shore*0.83);
	float line = f.r+(f.b-0.5)*0.42+(seed-0.42)*0.42;
	float path = smoothstep(0.49,0.88,line);
	vec3 clay = soil*vec3(0.73,0.68,0.58)+vec3(0.095,0.057,0.028);
	clay *= 0.85+0.23*smoothstep(0.74,1.0,line);
	// Worn paving fragments, with irregular joints instead of another mesh.
	vec2 cell = p*vec2(2.2,2.85)+0.085*vec2(seed,soil.g);
	cell.x += 0.5*mod(floor(cell.y),2.0);
	float pick = fract(sin(dot(floor(cell),vec2(27.5,91.3)))*4537.1);
	vec2 edge = abs(fract(cell)-0.5);
	float stone = (1.0-smoothstep(0.36,0.485,length(edge*edge)*2.0))*smoothstep(0.45,0.93,pick+f.b*0.26);
	clay = mix(clay,vec3(0.53,0.45,0.34)*(0.72+soil.g),stone*0.54);
	ALBEDO = mix(lawn,clay,path);
	ROUGHNESS = 0.94;
	EMISSION = ground_current(p);
}
