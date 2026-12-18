shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D field : filter_linear_mipmap,repeat_disable;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
varying vec3 w;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
}

void fragment() {
	vec2 p=w.xz;
	vec4 mask=texture(field,p/128.+.5);
	vec4 g=texture(grain,p*.103);
	vec4 fine=texture(grain,p*.237);
	vec4 stain=texture(grain,p*.024);
	// Sand drifts across the windward edge of the paving.
	float bank=(stain.r-.5)*.51+(fine.r-.5)*.39+(g.r-.5)*.48;
	float path=smoothstep(.15,.83,mask.r+bank);
	float flags=smoothstep(.51,.91,mask.a+bank*2.35);
	float shade=1.-.56*mask.g;
	vec3 sand=mix(vec3(.413,.202,.141),vec3(.817,.586,.335),stain.r*.55+g.r*.45);
	float dunes=smoothstep(.2,.72,stain.r+bank*.35);
	sand*=.856+fine.r*.201+fine.a*.088+(g.a-.5)*.245*dunes;
	vec3 earth=mix(vec3(.224,.118,.10),vec3(.576,.358,.192),.6*g.r+.4*stain.r);
	vec3 chips=mix(earth*.46,vec3(.641,.44,.281),fine.g);
	earth=mix(earth,chips,smoothstep(.33,.79,stain.a+bank));
	vec3 col=mix(sand,earth,path);
	// Irregularly buried sandstone flags with a bevel catching the light.
	vec2 cell=p*vec2(.73,.97)+.059*(fine.r-.5);
	cell.x+=.5*mod(floor(cell.y),2.);
	vec2 uv=fract(cell);
	vec2 edge=min(uv,1.-uv);
	float d=min(edge.x*1.35,edge.y);
	float stone=fract(sin(dot(floor(cell),vec2(34.84,16.88)))*4134.);
	float bevel=smoothstep(.016,.052,d);
	vec3 tile=mix(vec3(.349,.202,.178),vec3(.683,.439,.247),stone*.53+g.r*.47);
	tile*=.61+bevel*(.39+(1.-smoothstep(.056,.097,d))*dot(vec2(-.37,.66),uv-.5));
	tile*=.84+.28*fine.r-.25*(1.-smoothstep(.044,.12,fine.b));
	col=mix(col,tile,flags);
	// Ash apron and cooling basalt on the outer edge of the three vents.
	float heat=smoothstep(.115,.673,mask.b+bank*.29);
	float crack=1.-smoothstep(.032,.19,g.b);
	vec3 ash=mix(vec3(.092,.066,.094),vec3(.327,.189,.159),g.g+bank*.32);
	col=mix(col,ash,heat);
	col*=.95+.10*fine.a;
	col=mix(col,sqrt(max(col,vec3(0.))),.19);
	ALBEDO=col*.9*shade;
	EMISSION=col*.22*shade+vec3(.039,.030,.039)
		+vec3(.77,.15,.018)*crack*pow(heat,3.)*smoothstep(.34,.62,fine.r);
	ROUGHNESS=.95;
}
