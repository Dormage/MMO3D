shader_type spatial;
render_mode cull_disabled;
uniform vec4 tint : source_color;
uniform bool paint;
uniform vec4 radiance;
uniform float metal;
uniform vec4 light : source_color;
uniform vec3 direction;
uniform vec2 pulse = vec2(0.);
varying float facet;

void vertex() {
	facet = dot(VERTEX, direction);
}

void fragment() {
	if (!FRONT_FACING) NORMAL = -NORMAL;
	float rim = pow(1.-clamp(dot(NORMAL, VIEW),0.,1.),3.);
	float cut = abs(fract(facet-pulse.x*1.52)-.5);
	float wave = 1.-smoothstep(.0,.072+fwidth(facet),cut);
	vec3 stone = tint.rgb*(paint ? COLOR.rgb : vec3(1.));
	ALBEDO = stone;
	METALLIC = metal;
	ROUGHNESS = .33-.15*pulse.y;
	EMISSION = radiance.rgb + stone*rim*.22
		+ light.rgb*pulse.y*(.15+.61*rim+.73*wave);
}
