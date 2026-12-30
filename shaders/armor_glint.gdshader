shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;
#include "res://shaders/armor_light.gdshaderinc"
#include "res://shaders/glow_coverage.gdshaderinc"
uniform bool spark = false;
varying float wave;
void vertex() {
	wave = pulse(float(INSTANCE_ID)*1.51);
	vec4 centre = VIEW_MATRIX * MODEL_MATRIX[3];
	centre.xy += VERTEX.xy * length(MODEL_MATRIX[0].xyz) * (.8+.34*wave);
	POSITION = PROJECTION_MATRIX * centre;
}

void fragment() {
	vec2 p = abs(UV*2.-1.);
	float radius = length(p);
	if (radius >= 1.) discard;
	float fog = pow(1.-radius,3.);
	float ray = max(0.,1.-sqrt(p.x)-sqrt(p.y));
	vec3 light = accent.rgb*fog*(.47+.54*wave) + enamel(wave)*ray*wave*1.6;
	float alpha = lit ? .31*(tier-3.) : 0.;
	if (spark) {
		light = accent.rgb*fog + vec3(1.)*ray*2.;
		alpha *= COLOR.a;
	}
	cover(light,alpha);
	ALBEDO = light;
	ALPHA = alpha;
}
