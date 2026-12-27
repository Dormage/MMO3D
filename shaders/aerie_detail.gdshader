shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
#include "res://shaders/azure_current.gdshaderinc"
uniform int kind;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
#include "res://shaders/aerie_garden.gdshaderinc"
varying vec3 p;

void vertex(){
	p=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	float wind=breeze(p.xz,TIME);
	if(kind==1){
		if(on_paving(p)) VERTEX.y-=1.;
		VERTEX.x+=.052*wind*sin(p.y*1.2);
		VERTEX.y+=.036*sin(TIME*2.5+p.z*1.3+p.x*.72);
	}
	if(kind==2){
		VERTEX.y+=.019*sin(TIME*1.44+p.x*.73+p.z);
	}
	if(kind==3){
		float wave=sin(TIME*3.+p.x*2.9+p.z*2.4);
		VERTEX.y+=.092*wave+.046*wind;
		VERTEX.x+=.09*wind;
	}
}

void fragment(){
	// Thin two-sided foliage gets diffuse light from the sky on both sides.
	vec3 up=VIEW_MATRIX[1].xyz;
	vec3 n=dot(NORMAL,up)<0. ? -NORMAL : NORMAL;
	NORMAL=normalize(mix(n,up,kind==1 ? .57 : .22));
	vec3 c=COLOR.rgb;
	float sky=.5+.5*dot(NORMAL,VIEW);
	if(kind==4){
		float fleck=texture(grain,p.xz*.19).r;
		c*=.81+.32*fleck;
	}
	ALBEDO=c*.68;
	EMISSION=c*(kind==1 ? .33+.08*sky : .345)+vec3(.025,.037,.059);
	if(kind==4) EMISSION+=ground_current(p.xz);
	ROUGHNESS=.8;
}
