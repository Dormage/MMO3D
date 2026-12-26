shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D banks : filter_linear_mipmap,repeat_disable;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
#include "res://shaders/ossivar_blight.gdshaderinc"
varying vec3 w;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
}

void fragment() {
	vec2 p=w.xz;
	vec4 field=texture(banks,p/256.+.5);
	vec4 g=texture(grain,p*.073);
	vec4 small=texture(grain,p*.228);
	vec4 broad=texture(grain,p*.023);
	float shift=.42*(g.r-.5)+.32*(small.r-.5);
	float path=smoothstep(.22,.91,field.r+shift);
	float damp=smoothstep(.26,.55,field.b+shift*.18);
	float lichen=smoothstep(.24,.83,broad.r*.65+field.a*.35+shift);
	vec3 moss=mix(vec3(.092,.205,.216),vec3(.373,.534,.223),lichen);
	moss=mix(moss,vec3(.15,.303,.276),damp);
	vec3 peat=mix(vec3(.315,.199,.161),vec3(.615,.442,.253),.44*small.r+.56*field.a);
	vec3 col=mix(moss,peat,path);
	float gravel=smoothstep(.36,.86,g.r+.26*shift)*(.43+.4*path);
	col*=.84+.26*small.r+gravel*(small.g-.45);
	// Exposed slabs of warm slate break through at worn sections of the path.
	float slab=smoothstep(.41,.89,broad.r+.31*(g.r-.5))*path;
	col=mix(col,vec3(.427,.316,.257)*(.52+g.g+.27*small.r),slab);
	float wet=smoothstep(.34,.52,field.b+shift*.13);
	col=mix(col,vec3(.137,.202,.17)*(.64+.72*small.g),wet);
	float occlusion=1.-.57*field.g;
	float wind=texture(grain,p*.017+TIME*vec2(.0031,-.002)).r;
	ALBEDO=col*occlusion*(.69+.38*wind);
	EMISSION=col*occlusion*.16+vec3(.018,.035,.049);
	ROUGHNESS=.94-.26*wet;
	poison(p,ALBEDO,EMISSION,ROUGHNESS);
}
