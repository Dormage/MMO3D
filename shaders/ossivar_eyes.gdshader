shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never, shadows_disabled;
uniform vec2 pulse;
uniform float blink;
void vertex() {
	float r = (.85+.51*pulse.y+.38*max(0.,blink))*length(MODELVIEW_MATRIX[0].xyz);
	MODELVIEW_MATRIX = mat4(vec4(r,0.,0.,0.),vec4(0.,r,0.,0.),vec4(0.,0.,r,0.),MODELVIEW_MATRIX[3]);
}
void fragment() {
	vec2 p = UV*2.-1.;
	float d = dot(p,p);
	float flare = max(0.,blink);
	float ray = exp(-44.*abs(p.y)-p.x*p.x*3.);
	float glow = exp(-5.*d)*(.28+.67*pulse.y+.64*flare)+ray*(.1+pulse.y+flare);
	ALBEDO = mix(vec3(.47,1.4,.036),vec3(1.,1.4,.61),flare);
	ALPHA = glow*(1.-smoothstep(.76,1.,d))*clamp(1.+blink,0.,1.);
}
