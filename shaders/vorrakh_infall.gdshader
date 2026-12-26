shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_add;
uniform vec3 focus;
uniform float charge;
uniform float radius;
varying vec2 arc;
void vertex() {
	// Three curved filaments draw heat off the outer fangs. The taper
	// winds faster near the eclipse and is swallowed before the drop.
	float u=UV.y;
	float strand=round(COLOR.r*2.);
	float a=TAU*strand/3.+2.9*charge+u*u*3.86;
	float r=radius*.818*pow(1.-u,.72);
	vec3 radial=vec3(cos(a),0.,sin(a));
	vec3 curl=vec3(-sin(a),0.,cos(a));
	VERTEX=radial*r+focus*vec3(u,u*u,u);
	VERTEX+=curl*(UV.x-.5)*(.57+.59*u)+radial*sin(u*15.-charge*12.)*.125;
	arc=UV;
}
void fragment(){
	float v=arc.y-1.6*charge;
	float x=arc.x-.5+.13*sin(21.*v+7.*arc.y);
	float glow=exp(-6.*abs(x));
	float sparks=pow(max(0.,cos(v*37.)),12.);
	float filaments=exp(-52.*abs(x+.084*sin(v*47.)));
	float pulse=smoothstep(.22,.56,charge)*(1.-smoothstep(.76,.92,charge));
	ALBEDO=vec3(1.,.092,.014)*glow+vec3(1.6,.59,.056)*(filaments+sparks*glow);
	ALPHA=pulse*smoothstep(.0,.08,arc.y)*(1.-smoothstep(.83,1.,arc.y))*(1.-smoothstep(.34,.5,abs(arc.x-.5)));
}
