shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_back, depth_draw_never, shadows_disabled;
// A round beam of venom. UV.y runs from the crossed blades to its front.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float span = 1.0;  // metres
uniform float clock;
uniform float power;
uniform float core;        // 1 for the inner rod, 0 for the coiling sheath

void vertex() {
	float s = UV.y*span;
	float a = UV.x*6.283185;
	float swell = 1.0+.16*sin(s*7.0-clock*34.0)+.10*sin(a*2.0+s*4.0-clock*21.0);
	float ends = smoothstep(0.0,.22,s)*.75+.25;
	VERTEX.xy *= swell*ends*power;
	VERTEX.z = s;
}
void fragment() {
	float s = UV.y*span;
	float round_ = clamp(dot(normalize(NORMAL),normalize(VIEW)),0.0,1.0);
	float coil = UV.x*2.0-s*.95+clock*3.4;
	float band = smoothstep(.35,.95,abs(fract(coil)-.5)*2.0);
	float fleck = smoothstep(.75,1.0,abs(fract(coil*2.0+s*.6)-.5)*2.0);
	float inner = pow(round_,1.4);
	float shell = band*smoothstep(0.0,.4,round_)+.35*fleck;
	vec3 hot = mix(tone,edge,.75*pow(round_,2.0))*1.25+vec3(.12)*pow(round_,5.0);
	ALBEDO = mix((tone*.95+edge*.35*fleck)*shell*.8,hot*inner,core)*power;
	ALPHA = mix(shell*.5,inner*.85,core)*power;
}
