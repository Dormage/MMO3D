shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D stone : source_color,repeat_enable,filter_linear_mipmap;
uniform sampler2D field : filter_linear_mipmap,repeat_disable;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
uniform int kind; // limestone, basalt, roof, pavement, bridge
varying vec3 w;
void vertex(){ w=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz; }
void fragment(){
	vec3 n=abs((INV_VIEW_MATRIX*vec4(NORMAL,0.0)).xyz);
	vec2 p=n.y>0.63?w.xz:vec2(n.x>n.z?w.z:w.x,w.y);
	if(kind==2) p=vec2(n.x>n.z?w.z:w.x,w.y);
	vec4 f=texture(field,(w.xz+128.)/256.);
	vec4 g=texture(grain,p*.145);
	float dirt=texture(stone,p*.38).r;
	vec2 tile=p*(kind==2?vec2(1.95,2.95):kind>=3?vec2(.8,1.24):vec2(1.04,2.04))+(g.r+dirt)*.046;
	tile.x+=0.5*mod(floor(tile.y),2.0);
	vec2 uv=fract(tile);
	vec2 d=min(uv,1.-uv)*vec2(1.55,1.);
	float edge=min(d.x,d.y);
	float bevel=smoothstep(.017,.068,edge);
	float light=1.-smoothstep(.06,.118,edge);
	float shade=fract(sin(dot(floor(tile),vec2(23.23,71.19)))*8452.32);
	vec3 rock=mix(vec3(.138,.158,.212),vec3(.337,.335,.366),shade*.51+g.r*.49);
	if(kind==1) rock*=.58;
	if(kind==2) rock=mix(vec3(.046,.044,.094),vec3(.138,.174,.26),shade)*(.48+uv.y*.76);
	if(kind>=3) rock*=vec3(.68,.77,.88);
	rock*=.63+.62*dirt+.36*g.r-.29*g.b;
	rock*=.39+bevel*(.61+light*dot(uv-.5,vec2(-.55,.65)));
	float moss=smoothstep(.47,.78,g.r*.69+g.a*.31+f.a*.17);
	rock=mix(rock,rock*vec3(.38,.81,.56),moss);
	if (kind==4 && n.y>.68) {
		float band=abs(abs(w.z+8.)-2.54);
		rock=mix(rock,vec3(.39,.228,.082),1.-smoothstep(.016,.043,abs(band-.097)));
	}
	rock=mix(rock,sqrt(max(rock,vec3(0.))),.43);
	ALBEDO=rock*.78;
	EMISSION=rock*.33+vec3(.023,.037,.062)+vec3(.158,.065,.016)*f.b+vec3(.034,.085,.023)*smoothstep(.13,.56,f.g);
	ROUGHNESS=.79;
}
