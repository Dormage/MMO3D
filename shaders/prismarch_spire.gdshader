shader_type spatial;
render_mode unshaded, cull_disabled;
uniform float flash;
uniform bool suspended;
uniform bool luminous = false;
void fragment() {
	float h=UV.y;
	float v=abs(UV.x-.5);
	float bevel=smoothstep(.408,.5,v);
	float gleam=pow(1.-abs(dot(NORMAL,VIEW)),3.);
	float flame=abs(fract(1.63*h+.12*UV.x+.22*NORMAL.x)-.5);
	float light=1.-smoothstep(0.,.04,flame);
	vec3 body=mix(vec3(.075,.012,.195),COLOR.rgb,smoothstep(.1,.88,h));
	vec3 tip=mix(COLOR.rgb,vec3(.64,.89,1.),.61);
	vec3 stone=body*(.63+.34*NORMAL.y+.25*NORMAL.x);
	if (suspended) stone+=COLOR.rgb*(.62+.3*NORMAL.x);
	ALBEDO=stone+tip*(bevel*.42+.21*gleam+light*.23+smoothstep(.78,.97,h)*.69+flash*.72);
	if (luminous) {
		vec3 flux=COLOR.rgb*(.63+.42*h+.41*NORMAL.x);
		ALBEDO+=flux+tip*(bevel+.19*light);
	}
}
