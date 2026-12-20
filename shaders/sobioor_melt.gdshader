shader_type spatial;
render_mode unshaded, cull_disabled;
uniform sampler2D grain : filter_linear_mipmap, repeat_enable;
uniform sampler2D field : filter_linear_mipmap, repeat_disable;
varying vec2 p;
void vertex() {
	p=(MODEL_MATRIX*vec4(VERTEX,1.)).xz;
}

void fragment() {
	// Two scales of drifting plates. The distance texture replaces nine
	// trigonometric Voronoi searches for every pixel of the lake.
	vec2 flow=(p.x < -68. ? vec2(.011,-.44) : vec2(.043,-.021))*TIME;
	vec2 warp=texture(grain,p*.106+flow*.14).ra-.5;
	vec2 q=p+warp*.45+flow;
	vec4 plates=texture(grain,q*.053);
	vec4 small=texture(grain,q*.147-flow*.12+warp*.024);
	float heat=texture(grain,p*.047-flow*.084+warp*.023).r;
	float edge=1.-smoothstep(.65,.847,texture(field,p/256.+.5).b);
	float molten=.66*heat+.32*small.r+.24*edge;
	float d=min(plates.b,.23+small.b*.65)+.076*(small.a-.5);
	float flame=1.-smoothstep(.069,.316,d);
	float fissure=1.-smoothstep(.076,.542+molten*.16,d);
	float pulse=.5+.5*sin(p.x*1.31+p.y*.89+TIME*1.7+plates.r*4.);
	float crust=smoothstep(.23,.76,plates.g)*smoothstep(.22,.6,small.b);
	vec3 rock=mix(vec3(.065,.029,.063),vec3(.378,.064,.03),molten*.91+.23*small.r);
	rock*=1.-crust*.53;
	vec3 river=mix(vec3(.81,.072,.012),vec3(1.,.345,.04),smoothstep(.29,.83,molten));
	vec3 col=mix(rock,river,clamp(fissure+smoothstep(.5,.79,molten)*.78,0.,1.));
	vec3 core=mix(vec3(1.,.341,.021),vec3(1.,.865,.346),clamp(molten*.9+pulse*.29,0.,1.));
	ALBEDO=mix(col,core,clamp(flame*(.51+molten*.89)+edge*.24,0.,1.));
	if (p.x < -68.) ALBEDO+=vec3(.39,.085,.006)*(.34+pulse*.29+flame*.7);
}
