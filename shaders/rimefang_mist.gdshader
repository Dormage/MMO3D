shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
varying vec4 cloud;
void vertex() {
	vec3 p=MODELVIEW_MATRIX[3].xyz;
	p.xy+=VERTEX.xy*vec2(length(MODEL_MATRIX[0].xyz),length(MODEL_MATRIX[1].xyz));
	POSITION=PROJECTION_MATRIX*vec4(p,1.);
	cloud=INSTANCE_CUSTOM;
}
void fragment() {
	vec2 p=2.*UV-1.;
	float drift=cloud.x;
	float ruffle=sin(p.x*7.+drift)*sin(p.y*8.-drift)+.42*cos(dot(p,vec2(17.,12.))+drift);
	float d=dot(p,p)+.105*ruffle;
	float veil=1.-smoothstep(.02,.93,d);
	ALBEDO=mix(vec3(.18,.37,.79),vec3(.68,1.,1.),clamp(.17+.71*veil+.22*ruffle,0.,1.));
	ALPHA=veil*cloud.y;
}
