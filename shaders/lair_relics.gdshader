shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

// The Blender batches use UV.x for the finish and UV.y for bend weight.
// Flicker, pendant glow and cloth motion need no auxiliary lights or bones.
uniform sampler2D mineral : source_color, repeat_enable, filter_linear_mipmap;
varying vec3 world;
varying float strength;
void vertex() {
	float kind = round(UV.x);
	world = (MODEL_MATRIX * vec4(VERTEX,1.)).xyz;
	strength = 1.;
	if (kind == 3.) {
		float beat = TIME*1.35+world.x*.64+world.z*.8-UV.y*5.;
		VERTEX.xz += vec2(.15,.23)*UV.y*UV.y*(sin(beat)+.4*sin(beat*1.76));
	} else if (kind == 4.) {
		float a = TIME*5.2+world.x*4.+world.z*3.-UV.y*4.;
		VERTEX.xz += vec2(.23*sin(a),.2*cos(a*1.52))*UV.y;
		VERTEX.y += .24*sin(a*1.23)*UV.y;
		strength = 1.4-UV.y+.16*cos(a);
	} else if (kind == 5.) {
		float p = fract(TIME*.45+world.x*1.73+world.z);
		VERTEX.y += 1.85*p;
		VERTEX.xz += vec2(.28,.11)*sin(9.*p);
		strength = sin(PI*p);
	} else if (kind == 2.) {
		strength = .92+.17*sin(TIME*1.65+world.x+world.z);
	}
}

void fragment() {
	float kind = round(UV.x);
	vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL,0.)).xyz);
	float facet = .53+.47*abs(dot(n,normalize(vec3(.39,.8,.36))));
	vec3 base = COLOR.rgb;
	float metal = float(kind == 1.);
	vec3 light = vec3(.32,.33,.54) * facet;
	if (kind == 0.) {
		vec2 uv = vec2(world.x+world.z*.8, world.y+world.z*.31)*.17;
		float detail = texture(mineral,uv).r;
		base = sqrt(base) * (.58+.72*detail);
		light = vec3(.38,.38,.55)*facet;
	} else if (kind == 1. || kind == 3.) {
		light = vec3(.56,.47,.36)*facet;
	} else if (kind == 2.) {
		light = vec3(1.48*facet*strength);
	} else if (kind == 4. || kind == 5.) {
		light = vec3(2.4,1.42,.84)*strength;
	} else if (kind == 6.) {
		light = vec3(.21,.17,.23);
		base *= .38;
	}
	ALBEDO = base*.68;
	ROUGHNESS = .84-.38*metal;
	METALLIC = metal*.46;
	SPECULAR = .16+metal*.28;
	EMISSION = base*light;
}
