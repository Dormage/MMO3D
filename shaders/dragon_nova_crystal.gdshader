shader_type spatial;
render_mode unshaded, cull_disabled;

uniform vec4 core : source_color;
uniform vec4 tip : source_color;
uniform vec4 dark : source_color;
varying float facet;

void vertex() {
	facet = .5+.5*dot(normalize(MODEL_NORMAL_MATRIX*NORMAL),normalize(vec3(.4,.6,.7)));
}

void fragment() {
	// Each vertical facet has a separate UV island and a bevel of light.
	float edge = 1.-smoothstep(.0,.064,min(UV.x,1.-UV.x));
	float flash = pow(.5+.5*sin(UV.y*10.-TIME*5.+facet*4.),6.);
	float crown = smoothstep(.62,1.,UV.y);
	vec3 body = mix(dark.rgb,core.rgb,clamp(facet*facet+.29*UV.y,.02,.94));
	ALBEDO = body*(.42+.5*facet) + tip.rgb*(.18*flash+.43*crown+.37*edge);
}
