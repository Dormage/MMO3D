shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
uniform int kind;
uniform bool cutaway;
varying vec3 w;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	if (kind==2 || kind==3 || kind==4) {
		float wind=breeze(w.xz,TIME)+.32*sin(TIME*3.13+w.x*3.6);
		VERTEX.xz+=wind*vec2(.033,.048)*(kind==4?2.36:1.);
	} else if (kind==5 && w.y<.65) {
		VERTEX.y+=.018*sin(TIME*1.51+w.z*1.2+w.x*.87);
	} else if (kind==6) {
		// Rodrigues rotation around the axle of the sluice wheel.
		vec3 axis=vec3(.642788,0.,.766044);
		vec3 pivot=vec3(77.,2.12,31.)+axis*3.;
		vec3 v=w-pivot;
		float t=-.48*TIME;
		VERTEX=pivot+v*cos(t)+cross(axis,v)*sin(t)+axis*dot(axis,v)*(1.-cos(t));
		NORMAL=NORMAL*cos(t)+cross(axis,NORMAL)*sin(t)+axis*dot(axis,NORMAL)*(1.-cos(t));
	}
}

void fragment() {
	vec3 up=VIEW_MATRIX[1].xyz;
	vec3 n=dot(NORMAL,up)<0. ? -NORMAL : NORMAL;
	NORMAL=normalize(mix(n,up,kind==4?.44:.21));
	vec3 c=COLOR.rgb;
	vec4 g=texture(grain,(w.xz+vec2(.33,.51)*w.y)*.161);
	if(kind==1 || kind==6) {
		vec2 grain_axis=vec2(.71,.71);
		if(w.x< -40.) grain_axis=vec2(.42,.91);
		else if(w.x>0.) grain_axis=vec2(.026,1.);
		else if(w.z< -15.) grain_axis=vec2(-.94,.34);
		vec2 planks=vec2(dot(w.xz,grain_axis),dot(w.xz,vec2(grain_axis.y,-grain_axis.x)));
		float grainline=texture(grain,planks*vec2(.055,.185)+.001*w.y).a;
		c*=.707+.46*grainline+.25*g.r;
		c=mix(c,vec3(.061,.154,.135),.59*(1.-smoothstep(.07,.82,w.y)));
	}
	if(kind==4) {
		// Do not let the highest fronds fill the follow camera on approach.
		if(cutaway) {
			float fringe=smoothstep(.04,.31,length(SCREEN_UV-.5));
			float fade=(1.-fringe)*smoothstep(4.,7.,w.y);
			if(fract(dot(floor(FRAGCOORD.xy),vec2(.75488,.56984))) < fade) discard;
		}
		c*=.77+.36*g.r+.22*g.g;
	}
	ALBEDO=c*.73*(.83+.29*g.r);
	EMISSION=c*.23+vec3(.012,.029,.035);
	if(kind==7) {
		ALBEDO=vec3(0.);
		EMISSION=c*(1.59+.27*sin(TIME*2.6+w.x*1.2+w.z));
	}
	ROUGHNESS=.79;
}
