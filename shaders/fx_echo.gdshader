shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_back, depth_draw_never, shadows_disabled;
// Ghostly copy of a monster: glowing outline, faint body, light sweeping through it.
uniform vec4 tone : source_color = vec4(1.0);
varying vec3 at;
void vertex() { at = (MODEL_MATRIX*vec4(VERTEX,1.0)).xyz; }
void fragment() {
	float rim = pow(1.0-abs(dot(normalize(NORMAL),normalize(VIEW))),1.4);
	float sweep = pow(.5+.5*sin(at.y*7.0-TIME*10.0),4.0);
	float veil = (.16+.85*rim+.25*sweep)*tone.a;
	ALBEDO = (tone.rgb+mix(tone.rgb,vec3(1.0),.4)*rim*.35)*veil;
	ALPHA = clamp(veil*.65,0.0,1.0);
}
