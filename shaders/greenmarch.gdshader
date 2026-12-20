shader_type spatial;
render_mode specular_disabled;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
uniform sampler2D field_map : filter_linear_mipmap,repeat_disable;
uniform bool simple;
varying vec3 world;

void vertex() {
	world = VERTEX;
}

void fragment() {
	vec2 p = world.xz;
	vec3 field = texture(field_map, p*(5./2048.)+.5).rgb;
	vec4 broad = texture(grain,p*.043);
	vec4 small = texture(grain,p*.22);
	float light = texture(grain,p*.014+TIME*vec2(.002,-.0013)).r;
	float shift = broad.r-.5;
	float grit = small.r-.5;
	float blend = smoothstep(-.09,1.08,COLOR.r+.49*shift+.17*grit);
	vec3 meadow = mix(vec3(.127,.261,.146),vec3(.351,.436,.152),blend);
	meadow = mix(meadow,vec3(.375,.458,.177),COLOR.b*.24);
	float moss = smoothstep(.51,.68,small.r+.35*shift);
	meadow *= .897+.14*moss+.205*grit+.095*shift;
	// Soft worn margins with two brighter wagon ruts running down each road.
	float track = field.r+.16*shift+.095*grit;
	float road = 1.-smoothstep(.325,.57,track);
	float ruts = 1.-smoothstep(.021,.065,abs(field.r+.052*shift-.205));
	float stone = smoothstep(.405,.65,broad.g+.4*grit);
	vec3 dust = mix(vec3(.367,.245,.144),vec3(.60,.448,.275),.54+.69*shift+.48*grit);
	dust *= .884+.142*ruts+.072*stone;
	if (!simple) {
		vec4 fine = texture(grain,p*.56);
		dust *= .889+.2*fine.g;
		meadow *= .9+.18*fine.a;
	}
	vec3 col = mix(meadow,dust,road);
	float strand = 1.-smoothstep(.51,.689,field.b+.056*grit+.07*shift);
	vec3 sand = mix(vec3(.236,.265,.224),vec3(.741,.637,.427),smoothstep(.48,.594,field.b+.029*grit));
	col = mix(col,sand*(.79+.31*small.g+.27*shift),strand);
	if (COLOR.g>.0) {
		vec2 uv = vec2(p.x+p.y*.47,world.y+sin(p.x*.31)*.52);
		vec4 shale = texture(grain,uv*vec2(.046,.124));
		float seam = smoothstep(.19,.62,shale.g+.45*grit);
		float snow = smoothstep(20.,32.,world.y+shift*12.+grit*6.);
		vec3 cliff = mix(vec3(.135,.137,.164),vec3(.35,.323,.318),.15+.28*seam+.54*shift+.43*shale.a);
		// Darken the foot of the ridge. Moss collects in damp gullies.
		float damp = (1.-smoothstep(3.,16.,world.y))*smoothstep(.19,.62,broad.r+.31*grit);
		cliff = mix(cliff,cliff*vec3(.65,.94,.46),damp);
		cliff *= .76+.22*smoothstep(1.,9.,world.y);
		col = mix(col,mix(cliff,vec3(.86,.886,.92),snow),smoothstep(.0,.32,COLOR.g));
	}
	float shade = (1.-.60*field.g)*(.817+.253*light);
	ALBEDO = col*shade;
	EMISSION = col*shade*vec3(.068,.081,.099);
	ROUGHNESS = .92;
}
