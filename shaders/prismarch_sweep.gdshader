shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_add, shadows_disabled;
uniform float cursor;
void fragment() {
	float age=cursor-UV.x;
	float fade=smoothstep(.70,.837,UV.x)*(1.-smoothstep(.0,.224,age))*step(0.,age);
	float y=UV.y;
	float strand=abs(y-.58-.25*age);
	float trail=exp(-6.*strand)+1.2*exp(-48.*strand);
	float edge=abs(y-.16)+.14*age;
	vec3 tint=mix(vec3(.69,.06,.98),vec3(.012,.85,1.),smoothstep(.13,.74,y));
	ALBEDO=tint*(trail+1.86*exp(-48.*edge))+.89*exp(-27.*strand);
	ALPHA=fade*min(1.,9.*min(y,1.-y));
}
