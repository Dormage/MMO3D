shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
uniform int kind;
uniform bool clear_player = false;
uniform sampler2D flecks : repeat_enable, filter_linear_mipmap;
varying vec3 w;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	float wind=breeze(w.xz,TIME)+.38*sin(TIME*3.7+w.x*3.08+w.y);
	// UV stores distance below the market cord and the phase of its knot.
	// Use a single pendulum angle across glass, frame and trim.
	if(UV.x>0. || abs(UV.y)>.001) {
		float push=.16*sin(TIME*1.41-UV.y)+.07*sin(TIME*2.39-UV.y*1.69);
		if(kind==2 || kind==3) push=1.48*push+.066*sin(TIME*4.4-UV.y*2.);
		VERTEX.xz+=UV.x*sin(push)*vec2(.908,.418);
		VERTEX.y+=UV.x*(1.-cos(push));
		if(kind==3) VERTEX+=normalize(INV_VIEW_MATRIX[3].xyz-w)*.013;
	} else if(kind==1) {
		VERTEX.xz+=wind*vec2(.047,.021)*smoothstep(.0,1.3,w.y);
	} else if(kind==2 || kind==3) {
		VERTEX.z+=.158*wind;
		VERTEX.x+=.052*wind;
		VERTEX.y+=.037*wind;
		if(kind==3) VERTEX+=normalize(INV_VIEW_MATRIX[3].xyz-w)*.013;
	} else if(kind==7) {
		VERTEX.xz+=wind*vec2(.11,.066)*smoothstep(.4,1.27,w.y);
	} else if(kind==5) {
		float a=TIME*.59+.075*sin(TIME*1.41);
		mat2 turn=mat2(vec2(cos(a),sin(a)),vec2(-sin(a),cos(a)));
		vec2 pivot=vec2(3.72,4.36);
		VERTEX.xy=pivot+turn*(VERTEX.xy-pivot);
		NORMAL.xy=turn*NORMAL.xy;
	}
}

void fragment() {
	// The follow camera looks at the player. Keep full crowns in the sun shadow map.
	if (kind==1 && clear_player && w.y>1.65 && PROJECTION_MATRIX[3].w==0.) {
		float gap=smoothstep(.72,1.52,length(VERTEX.xy));
		if (gap<fract(dot(FRAGCOORD.xy,vec2(.75487766,.56984029)))) discard;
	}
	if(!FRONT_FACING) NORMAL=-NORMAL;
	vec3 c=COLOR.rgb;
	float g=texture(flecks,(w.xz+vec2(.38,.93)*w.y)*.511).r;
	vec3 glow=vec3(.014,.012,.014);
	if(kind==1) {
		c*=.77+.39*g;
		float rim=1.-abs(dot(NORMAL,VIEW));
		glow+=c*(.39+.32*rim*rim);
	} else if(kind==6) {
		vec2 p=w.xz-(w.x<0.?vec2(-8.,2.):vec2(29.9,-1.5));
		float swell=texture(flecks,p*.71+TIME*vec2(.043,.16)).g;
		float ring=sin(24.*length(p)-TIME*3.4+swell);
		c=vec3(.028,.263,.335);
		glow=vec3(.028,.334,.416)*(.91+.6*swell)+vec3(.543,.848,.885)*smoothstep(1.48,1.78,ring+swell);
	} else if(kind==4) {
		glow+=vec3(1.33,.508,.072)*(.89+.115*sin(w.x+TIME*4.2));
	} else {
		c*=.81+.24*g;
		glow+=c*.26;
		if(kind==7) glow+=c*.31;
	}
	ALBEDO=c;
	EMISSION=glow;
	ROUGHNESS=.82;
}
