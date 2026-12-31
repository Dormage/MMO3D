shader_type spatial;
render_mode cull_disabled, unshaded;

#include "res://shaders/relic_motion.gdshaderinc"
uniform bool storm = false;
varying vec3 rest;

void vertex() {
	rest = VERTEX;
	VERTEX = stroke_position(rest);
	POSITION = relic_clip(PROJECTION_MATRIX * MODELVIEW_MATRIX * vec4(VERTEX,1.), CAMERA_VISIBLE_LAYERS);
}

void fragment() {
	float reach = abs(rest.x);
	float pulse = 0.5 + 0.5 * sin(clock * 2.0 - reach * 4.0 + rest.y);
	float flare = pow(pulse, 6.0);
	vec3 dye = COLOR.rgb;
	// UV.x marks the thin luminous inlays. UV.y marks membrane panels.
	if (UV.y > 0.5) {
		vec2 p = vec2(reach, rest.y);
		float grain = sin(p.y*24.0 + sin(p.x*17.0 + clock)*1.6);
		float fork = sin(p.x*12.0 + p.y*7.0 + grain + 0.55*sin(p.y*69.0 + clock));
		float veins = pow(abs(fork), 32.0) * smoothstep(0.55,1.0,pulse);
		if (storm) {
			// A branching bolt crawls from the shoulder to the outermost talon.
			float wave = fract(clock * 0.145);
			float x = p.x * 17.0;
			float k = floor(clock * 13.0);
			float branch = sin(x*1.6+k)*0.043 + sin(x*3.1+k)*0.027 + sin(9.0*x+k)*0.014;
			float path = p.y - 0.38 + branch + 0.24*sin(x*0.36 + k*.15);
			float bolt = 1.0-smoothstep(0.0,0.041,abs(path));
			bolt += 0.76*(1.0-smoothstep(0.0,0.024,abs(path+sin(x*.48)*.24)));
			float flash = smoothstep(0.0,.04,wave)*(1.0-smoothstep(.07,.25,wave));
			dye += flash * (bolt * (arc + .64) + arc*.16);
		}
		dye += arc * (0.32*veins + 0.07*grain*grain + 0.08*flare);
	}
	ALBEDO = dye * (1.0 + UV.x * (0.22 + 0.65*flare)) + arc * UV.x * flare * 0.32;
	#ifdef STEALTH
	ALPHA = 0.22;
	#endif
}
