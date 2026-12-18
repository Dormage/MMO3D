shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
uniform float phase;

void fragment() {
	float u=UV.x;
	float v=UV.y*2.-1.;
	float travel=u*16.-phase*74.;
	float flow=sin(travel+.73*sin(travel*1.7)+v*3.);
	float flame=abs(v+.12*flow+.052*sin(34.*u-59.*phase));
	float veil=(1.-smoothstep(.0,.97,flame))*(.48+.21*flow);
	float thread=exp(-19.*abs(flame-.39-.176*cos(travel*.86)));
	float core=exp(-15.*flame);
	float falloff=(1.-smoothstep(.8,1.,u))*smoothstep(.0,.06,u);
	ALBEDO=vec3(.074,.41,1.35)*veil+vec3(.37,1.,1.4)*(.57*thread+.82*core);
	ALPHA=falloff*(1.-smoothstep(.62,.85,phase))*.8;
}
