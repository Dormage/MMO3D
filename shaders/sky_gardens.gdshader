shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
uniform sampler2D paths : repeat_disable, filter_linear_mipmap;
uniform int layer = 0;
uniform vec3 statue_base;
uniform vec3 statue_right;
uniform vec3 head_shift;
uniform float wing_lift;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
varying vec3 world;
void vertex(){
	world = (MODEL_MATRIX * vec4(VERTEX,1.)).xyz;
	if(layer==10){
		vec3 rel=world-statue_base;
		float wings=smoothstep(1.7,7.8,abs(dot(rel,statue_right)))*smoothstep(1.,3.,rel.y);
		VERTEX+=head_shift*smoothstep(3.1,6.45,rel.y)*(1.-wings);
		VERTEX.y+=wing_lift*wings;
	}
	if(layer==9) VERTEX.y += .48*sin(TIME*4.+world.x+world.z);
	if(layer==1){
		VERTEX.x += .048*sin(world.x*.67+TIME*1.35+world.z*.53)*sin(world.y*1.2);
	}
	if(layer==5){
		VERTEX.x += sin(TIME*.058+world.z*.035)*8.;
		VERTEX.z += cos(TIME*.042+world.x*.025)*4.;
		VERTEX.y += cos(TIME*.07+world.x*.13)*.75;
	}
}
void fragment(){
	vec3 c = pow(max(COLOR.rgb,vec3(0.001)),vec3(0.68));
	if(!FRONT_FACING) NORMAL=-NORMAL;
	if(layer==1) c=pow(c,vec3(.70))*vec3(1.,1.17,1.08);
	if(layer==7) c=pow(c,vec3(.72));
	if(layer==8 || layer==10) c=pow(c,vec3(.60));
	if(layer==2){
		float light=.73+.26*sin(world.y*3.1-TIME*1.7+world.x);
		EMISSION=c*light + vec3(.1,.45,.65)*pow(1.-abs(dot(NORMAL,VIEW)),3.);
		EMISSION += vec3(.12,.62,.85)*pow(max(0.,cos(world.y*1.6-TIME*1.4+world.x*.6)),12.);
	}
	if(layer==3 || layer==4){
		vec2 uv=layer==3 ? world.xz*.19 : vec2((world.x+world.z)*.48,world.y*.062);
		float w=texture(vapor,uv+TIME*(layer==3 ? vec2(.021,.012) : vec2(.0,.39))).r;
		float foam=smoothstep(.57,.78,w);
		if(layer==3){
			float wave=texture(vapor,uv*vec2(.74,2.4)-TIME*vec2(.028,.066)).g;
			foam=.22*w+.63*smoothstep(.70,.81,.56*wave+.44*w);
			c*=.68+.46*wave;
		}
		c=mix(c*vec3(.39,.8,.99),vec3(.76,.99,1.),foam);
		EMISSION=c*.48;
	}
	if(layer==5){
		float n=(world.y+32.)/12.;
		c=vec3(.04);
		EMISSION=mix(vec3(.34,.55,.72),vec3(.96,.99,1.),smoothstep(.15,.83,n));
	}
	if(layer==6){
		float fleck=texture(vapor,world.xz*.44).r;
		float bank=texture(vapor,world.xz*.074).g;
		float path=texture(paths,(world.xz+128.)/256.).r;
		float blend=smoothstep(.22,.74,path+.51*(fleck-.5)+.37*(bank-.5));
		c=mix(mix(vec3(.24,.57,.45),vec3(.47,.81,.65),bank),vec3(.96,.91,.74),blend);
		c*=.77+.28*fleck+.21*bank;
		if(COLOR.g<.28 && COLOR.r>COLOR.g) c=vec3(.19,.10,.08);
		EMISSION=c*.1;
	}
	if(layer!=5){
		EMISSION += c * .38 + vec3(.035,.06,.085);
	}
	ALBEDO=c*.68;
	ROUGHNESS=.88;
}
