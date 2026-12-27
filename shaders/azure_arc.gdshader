shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never, shadows_disabled;
// A whole lightning fork is one instanced ribbon. Deflect the centre line
// in the two axes perpendicular to the bolt, then expand in camera space.
uniform float step_id;
uniform bool violet = false;
varying float energy;
float hash(float n) {
	return fract(sin(n)*4397.63)-.5;
}
void vertex() {
	float t=UV.x;
	float seed=INSTANCE_CUSTOM.x*41.+step_id*3.;
	float i=t*20.;
	float roughness=INSTANCE_CUSTOM.z;
	float bow=4.*t*(1.-t)*roughness;
	vec2 jitter=vec2(hash(seed+i*4.1),hash(seed*4.63-i*8.9));
	jitter+=vec2(sin(t*11.+seed),cos(t*14.+seed*2.7))*.55;
	vec3 center=(MODELVIEW_MATRIX*vec4(jitter*bow,t,1.)).xyz;
	vec2 dir=MODELVIEW_MATRIX[2].xy;
	vec2 side=vec2(-dir.y,dir.x)/max(.001,length(dir));
	float width=INSTANCE_CUSTOM.y*(.72+.28*sin(PI*t));
	center.xy+=side*width*(UV.y*2.-1.);
	POSITION=PROJECTION_MATRIX*vec4(center,1.);
	energy=INSTANCE_CUSTOM.w;
}
void fragment() {
	float v=abs(UV.y*2.-1.);
	float core=1.-smoothstep(.01,.13+.4*fwidth(v),v);
	float halo=pow(1.-v,3.);
	ALBEDO=vec3(.11,.44,1.)*halo+vec3(.56,1.15,1.36)*core;
	if (violet) ALBEDO=vec3(.63,.04,1.61)*halo+vec3(1.,.51,1.5)*core;
	ALPHA=energy;
}
