shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_add, shadows_disabled;
void vertex() {
	// Billboard each instanced star while retaining its socket position and size.
	vec3 center=(MODELVIEW_MATRIX*vec4(0.,0.,0.,1.)).xyz;
	POSITION=PROJECTION_MATRIX*vec4(center+VERTEX*length(MODEL_MATRIX[0].xyz),1.);
}
void fragment() {
	vec2 v=abs(UV-.5)*2.;
	float d=length(v);
	float crossbeam=exp(-39.*min(v.x,v.y))*exp(-3.2*d);
	float core=exp(-9.8*d);
	ALBEDO=COLOR.rgb*(.43*exp(-3.6*d)+crossbeam*1.3)+vec3(1.,.92,.94)*(core*2.+.32*crossbeam);
	ALPHA=(1.-smoothstep(.63,1.,d))*COLOR.a;
}
