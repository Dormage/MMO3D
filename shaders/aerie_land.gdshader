shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
#include "res://shaders/azure_current.gdshaderinc"
uniform sampler2D paths : repeat_disable, filter_linear_mipmap;
uniform sampler2D field : repeat_disable, filter_linear_mipmap;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
varying vec2 p;

void vertex() {
	p = (MODEL_MATRIX * vec4(VERTEX,1.)).xz;
}

void fragment() {
	if (!FRONT_FACING) NORMAL=-NORMAL;
	vec2 uv = (p+128.)/256.;
	vec4 baked = texture(field,uv);
	vec2 fine = texture(grain,p/10.5).rg;
	vec2 patches = texture(vapor,p*.033).rg;
	float tuft = texture(grain,p*.043+patches*.039).r;
	float cloud = texture(vapor,p*.008 - TIME*vec2(.004,.0015)).r;
	float sun = .83+.22*smoothstep(.22,.68,cloud);
	float verde = smoothstep(.18,.84,patches.r*.62+patches.g*.23+.48*(tuft-.32));
	vec3 grass = mix(vec3(.135,.405,.335),vec3(.59,.805,.38),verde);
	grass = mix(grass,vec3(.16,.54,.48),.48*smoothstep(.4,.8,patches.g));
	grass *= .75+.39*fine.r+.12*tuft;
	float path = texture(paths,uv).r;
	float mask = path+.43*(patches.g-.5)+.57*(tuft-.5)+.49*(fine.r-.5);
	float stone = smoothstep(.48,.69,mask);
	float mortar = smoothstep(.14,.46,mask);
	vec3 earth = mix(vec3(.51,.42,.29),vec3(.78,.667,.432),tuft);
	vec3 paving = mix(vec3(.72,.63,.51),vec3(.946,.866,.69),patches.r);
	paving *= .345+fine.g*1.10;
	vec3 c = mix(grass,mix(earth,paving,stone),mortar);
	c *= 1.-.41*smoothstep(.55,.96,baked.a);
	// Wet shoreline, crystalline bounce and baked contact darkening.
	c = mix(c,c*vec3(.52,.72,.74),smoothstep(.10,.27,baked.g));
	c *= sun*(1.-.52*baked.r);
	if (COLOR.r>COLOR.g && COLOR.g<.28) c=vec3(.126,.072,.062);
	ALBEDO=c*.73;
	EMISSION=c*.355+vec3(.019,.032,.05)+vec3(.01,.189,.223)*baked.b*(.85+.15*sin(TIME*1.8+p.x));
	ROUGHNESS=.94;
	EMISSION += ground_current(p);
}
