shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_back, depth_draw_never, shadows_disabled;
// Spectral shapes: jaws, hands, bells, shields. Bright rim, thin body, drifting light.
varying vec3 at;
varying flat vec4 hue;
void vertex() { at = VERTEX; hue = COLOR; }
void fragment() {
	float rim = pow(1.0-abs(dot(normalize(NORMAL),normalize(VIEW))),1.6);
	float drift = .5+.5*sin(at.y*9.0+at.x*5.0-TIME*9.0);
	float veil = (.22+.95*rim+.16*drift)*hue.a;
	ALBEDO = (hue.rgb+mix(hue.rgb,vec3(1.0),.35)*rim*rim*.5)*veil;
	ALPHA = clamp(veil*.7,0.0,1.0);
}
