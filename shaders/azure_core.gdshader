shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
uniform float phase;
uniform float force;
void vertex() {
	// Keep the vortex readable from the high follow camera.
	vec3 center=MODELVIEW_MATRIX[3].xyz;
	center.xy+=VERTEX.xy*length(MODEL_MATRIX[0].xyz);
	POSITION=PROJECTION_MATRIX*vec4(center,1.);
}
void fragment() {
	vec2 p=2.*UV-1.;
	float d=length(p);
	float a=atan(p.y,p.x+.00001);
	float flow=phase*14.;
	float angle=3.*a+9.*d-flow;
	float spiral=sin(angle+.48*sin(angle*2.+flow*.33)+sin(6.*a+flow)*.26);
	float swirl=exp(-9.*abs(spiral));
	float skin=abs(d-.43-.041*spiral-.025*sin(9.*a-flow));
	float veil=exp(-skin*9.);
	float wire=exp(-skin*78.);
	float heart=exp(-6.*d);
	float glint=exp(-abs(p.y)*75.)*(1.-d)*smoothstep(.29,.49,d);
	float halo=exp(-abs(d-.64-.14*sin(3.*a+flow+8.*d))*32.);
	vec3 deep=vec3(.011,.026,.26);
	vec3 azure=vec3(.035,.46,1.);
	vec3 sky=vec3(.21,1.,1.28);
	vec3 hue=deep+azure*(swirl*.84+veil*.84)+sky*(.27*halo+wire+.34*veil);
	ALBEDO=hue+vec3(1.,.79,.32)*(glint+1.6*heart);
	ALPHA=clamp(1.-smoothstep(.395,.49,d)+veil+swirl*(1.-d)+glint+halo*.54,0.,1.)
		*(1.-smoothstep(.74,1.,d))*force;
}
