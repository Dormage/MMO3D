shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// An open tube around Y, one unit wide and tall. INSTANCE_CUSTOM: width at the foot
// (1 at the top), spin, wobble, kind (0 fire or light, 1 whirling dust, 2 water).
varying flat vec4 info;
varying flat vec4 hue;
float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
float noise(vec2 p, float wrap) {
	vec2 i = floor(p), f = fract(p);
	f = f*f*(3.0-2.0*f);
	float a = mod(i.x,wrap), b = mod(i.x+1.0,wrap);
	return mix(mix(hash(vec2(a,i.y)),hash(vec2(b,i.y)),f.x),mix(hash(vec2(a,i.y+1.0)),hash(vec2(b,i.y+1.0)),f.x),f.y);
}
void vertex() {
	info = INSTANCE_CUSTOM; hue = COLOR;
	float v = VERTEX.y;
	float wide = mix(info.x,1.0,info.w > .5 && info.w < 1.5 ? pow(v,1.4) : v);
	VERTEX.xz *= wide;
	VERTEX.xz += vec2(sin(v*7.0+info.y*1.7),cos(v*6.0+info.y*1.3))*info.z*v;
}
void fragment() {
	float v = 1.0-UV.y, rim = abs(dot(normalize(NORMAL),normalize(VIEW)));
	float ends = smoothstep(0.0,.05,v)*(1.0-smoothstep(.6,1.0,v));
	float n, veil, hot;
	if (info.w < .5) {
		n = noise(vec2(UV.x*8.0+v*1.5,v*3.0-info.y*2.2),8.0)*.6+noise(vec2(UV.x*20.0,v*7.0-info.y*4.0),20.0)*.4;
		hot = pow(rim,2.0);
		veil = (.35+.9*n)*(.25+.75*rim)*ends;
	} else if (info.w < 1.5) {
		float x = UV.x+v*.9-info.y*.35;
		n = noise(vec2(x*7.0,v*5.0-info.y*.6),7.0)*.55+noise(vec2(x*18.0,v*16.0-info.y),18.0)*.45;
		veil = smoothstep(.28,.62,n)*(.55+.45*(1.0-rim))*smoothstep(0.0,.03,v)*(1.0-smoothstep(.75,1.0,v));
		hot = smoothstep(.72,.9,n)*.4;
	} else {
		n = noise(vec2(UV.x*10.0,v*4.0+info.y*2.0),10.0);
		veil = (.4+.6*n)*ends*(.4+.6*(1.0-rim));
		hot = smoothstep(.6,.9,n);
	}
	ALBEDO = (hue.rgb*(info.w > .5 && info.w < 1.5 ? .55+.75*n : 1.05)+mix(hue.rgb,vec3(1.0),.35)*hot*.4)*min(veil*hue.a,1.0);
	ALPHA = clamp(veil*(info.w > .5 && info.w < 1.5 ? 1.1 : .85)*hue.a,0.0,1.0);
}
