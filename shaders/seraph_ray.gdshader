shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, blend_add, depth_draw_never;
varying vec4 energy;

void vertex(){
	energy=INSTANCE_CUSTOM;
}

void fragment(){
	float x=abs(UV.x-.5);
	float flare=exp(-x*7.)+.64*exp(-abs(x-.112)*90.);
	float ray=exp(-x*24.)+.25*exp(-x*5.);
	float trail=energy.z*(ray+flare*.55)*(1.-smoothstep(.15,1.,UV.y));
	float halo=.45*energy.y*exp(-x*8.)*(1.-smoothstep(.26,.64,UV.y));
	vec3 sun=mix(vec3(1.,.45,.045),vec3(1.,.053,.17),energy.w);
	vec3 shade=mix(vec3(.37,.11,1.),vec3(.7,.058,1.),energy.w);
	ALBEDO=mix(sun,shade,energy.x)*(halo+trail);
	ALPHA=1.-smoothstep(.35,.5,x);
}
