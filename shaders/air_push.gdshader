shader_type spatial;
render_mode unshaded, blend_mix, cull_back, depth_draw_never, shadows_disabled;
// A dome of compressed air racing outwards. It bends the view behind it and
// catches the light along its rim. Without `bend` only the rim is drawn.
uniform sampler2D screen : hint_screen_texture, filter_linear, repeat_disable;
uniform float age;
uniform float bend;
uniform vec3 tone : source_color;
varying vec3 shell;

void vertex() { shell = normalize(VERTEX+vec3(0.0,.0001,0.0)); }

void fragment() {
	float facing = clamp(dot(normalize(NORMAL),normalize(VIEW)),0.0,1.0);
	float rim = pow(1.0-facing,2.6);
	float a = atan(shell.x,shell.z);
	// Streaks run up the dome, away from the blow.
	float streak = .5+.5*sin(a*17.0+3.0*sin(a*5.0));
	streak *= .5+.5*sin(shell.y*16.0-age*22.0+a*3.0);
	float base = smoothstep(0.0,.10,shell.y);
	float fade = pow(1.0-age,1.4);
	vec2 push = normalize(NORMAL).xy*(.25+rim)*.055*bend*fade;
	vec3 behind = texture(screen,SCREEN_UV-push).rgb;
	float light = (rim*.62+streak*rim*.55+.05)*fade;
	ALBEDO = mix(tone,behind,step(.001,bend)*clamp(1.0-light,0.0,1.0));
	ALPHA = mix(light*.8,smoothstep(0.0,.25,rim+.35)*min(1.0,fade*3.0),step(.001,bend))*base;
}
