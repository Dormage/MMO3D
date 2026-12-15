shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
uniform float phase;

float hash(vec2 p) {
	return fract(sin(dot(mod(p,256.),vec2(117.1, 202.7)))*43758.54);
}
float noise(vec2 p) {
	vec2 i=floor(p);
	vec2 f=smoothstep(vec2(0.), vec2(1.),fract(p));
	return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
	           mix(hash(i+vec2(0,1)),hash(i+1.),f.x), f.y);
}
void fragment() {
	float t=UV.x;
	float y=UV.y*2.-1.;
	vec2 p=vec2(6.*t-phase*27.,y*3.);
	float mist=noise(p)*.54+noise(p*2.7)*.32+noise(p*5.)*.14;
	float d=abs(y+.12*sin(14.*t-20.*phase)+.35*(mist-.5));
	float wave=pow(max(0.,1.-d),2.);
	float fade=(1.-smoothstep(.59,1.,t))*smoothstep(0.,.06,t);
	float core=exp(-d*10.)*(1.-t);
	float filament=exp(-abs(d-.43-.19*sin(17.*t-37.*phase))*43.);
	ALBEDO=vec3(.11,.47,1.)*wave*(mist+.2)+vec3(.47,1.,1.)*(core+.29*filament);
	ALPHA=fade*min(1.,mist*1.65);
}
