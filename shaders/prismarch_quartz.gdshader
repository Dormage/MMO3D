shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;
// Faux internal reflections. Opaque so the crown can overlap the pauldrons.
uniform vec3 tint : source_color;
uniform float charge;
uniform float life = 1.;
uniform float phase;
uniform bool metal;
uniform bool star;
varying vec3 pos;

void vertex() {
	pos = VERTEX;
}

void fragment() {
	vec3 n = normalize(NORMAL);
	float edge = pow(1.-abs(dot(n,VIEW)),2.3);
	vec3 reflected = reflect(-VIEW,n);
	float cut = dot(pos,vec3(.87,1.37,.94)) + dot(reflected,vec3(.28,.18,.56));
	float vein = abs(fract(cut*.86-phase)-.5);
	float sheen = smoothstep(.44,.49,vein);
	float stripe = fract(cut*2.7+.35*reflected.x);
	float light = .12+.72*smoothstep(.02,.94,stripe);
	if (metal) {
		ALBEDO = tint;
		ROUGHNESS = .28;
		METALLIC = .58;
		EMISSION = (vec3(1.,.45,.09)*(.21+.41*light+.58*edge+charge*.23)
			+ vec3(1.,.82,.47)*sheen*(.51+charge))*life;
	} else {
		// Dark roots, a bright tip and cold fire along the bevel.
		vec3 hue = mix(tint,vec3(.018,.021,.214),.43*(1.-light));
		vec3 glint = mix(vec3(.39,.17,1.),vec3(.16,.91,1.),smoothstep(.2,.8,light));
		float facet = .53+.38*reflected.y;
		ALBEDO = hue*(.36+light*.45);
		ROUGHNESS = .21;
		METALLIC = .23;
		vec3 inner = hue*(.47+light*.82+facet*.45);
		inner += glint*edge*1.14+sheen*(.37+.66*edge)*mix(tint,vec3(.82,.98,1.),.55);
		inner += pow(max(0.,dot(reflected,normalize(vec3(-.2,.64,.84)))),12.)*.55;
		inner = mix(inner,glint*1.48+vec3(.36,.57,.97)*(edge+sheen),charge*charge*.68);
		if (star) inner = vec3(.64,1.35,1.8);
		EMISSION = (inner*(.88+charge*.32)+charge*vec3(.012,.036,.091))*life;
	}
}
