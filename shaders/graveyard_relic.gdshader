shader_type spatial;
render_mode cull_disabled, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
#include "res://shaders/winters_maw.gdshaderinc"
uniform sampler2D field : filter_linear_mipmap,repeat_disable;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
uniform int kind; // slate, moss, bone, thorn, twig, weathered timber
varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX,1.)).xyz;
	if (kind == 4) {
		VERTEX.x += .048 * breeze(world.xz,TIME) * smoothstep(2.,6.,world.y);
	}
}

void fragment() {
	vec3 n = (INV_VIEW_MATRIX * vec4(NORMAL,0.)).xyz;
	vec2 p = abs(n.y)>.72 ? world.xz : vec2(abs(n.z)>abs(n.x) ? world.x : world.z,world.y);
	vec4 g = texture(grain,p * (kind>=3 ? vec2(.55,.125) : vec2(.27)));
	vec4 f = texture(field,(world.xz+128.)/256.);
	float stain = texture(grain,world.xz*.066+world.y*.022).r;
	float edge = smoothstep(.56,.82,n.y);
	float age = smoothstep(.43,.73,.6*stain+g.r*.42+edge*.11);
	vec3 col = mix(vec3(.108,.118,.165),vec3(.31,.349,.383),g.r);
	if (kind == 2) {
		col = mix(vec3(.12,.111,.145),vec3(.54,.44,.309),g.r) * (.79+.21*stain);
	} else if (kind >= 3) {
		col = mix(vec3(.044,.033,.074),vec3(.264,.17,.19),g.r);
		col *= .63 + g.a*.8;
		if (kind==4) col *= vec3(1.25,1.08,1.13);
		if (kind==5) col *= vec3(1.65,1.02,.58);
	}
	if (kind != 5) col = mix(col,vec3(.072,.176,.129)*(.75+g.a),age*.7+(kind==1?.25:0.));
	col *= (1.-.45*g.b) * (.72+.27*stain+.23*edge);
	float foot = 1.-smoothstep(.0,.83,world.y);
	col *= 1.-foot*.38;
	vec3 rim = vec3(.034,.059,.084)*pow(1.-abs(dot(VIEW,NORMAL)),3.);
	col = mix(col,sqrt(max(col,vec3(0.))),.44);
	ALBEDO = col*.76;
	EMISSION = col*.37 + vec3(.034,.042,.062) + rim + vec3(.065,.19,.035)*smoothstep(.17,.56,f.g)*(1.-smoothstep(.4,2.,world.y))
		+ f.b*vec3(.16,.055,.012);
	if (kind==6) {
		float haze=smoothstep(-1.,15.,world.y);
		ALBEDO=vec3(.018,.021,.049);
		EMISSION=mix(vec3(.079,.114,.163),vec3(.134,.127,.211),haze)*(.83+stain*.37);
	} else if (kind==7) {
		float stripe=step(.51,fract((world.z+g.r*.013)*1.62));
		ALBEDO=mix(vec3(.141,.039,.096),vec3(.283,.067,.102),stripe);
		EMISSION=ALBEDO*.39;
	}
	ROUGHNESS = .87;
	if (kind==3 || kind==4) {
		float ice=rime(world,g.r,true);
		float coat=ice*(.24+.42*edge+.36*g.r);
		ALBEDO=mix(ALBEDO,vec3(.48,.84,1.),coat);
		EMISSION+=vec3(.17,.48,.72)*coat;
		ROUGHNESS=mix(ROUGHNESS,.32,ice);
	}
}
