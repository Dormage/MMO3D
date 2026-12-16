shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled;
varying float pulse;
void vertex(){
	float size=length(MODEL_MATRIX[0].xyz);
	MODELVIEW_MATRIX=VIEW_MATRIX*mat4(INV_VIEW_MATRIX[0],INV_VIEW_MATRIX[1],INV_VIEW_MATRIX[2],MODEL_MATRIX[3]);
	VERTEX*=size;
	pulse=(.75+.22*sin(TIME*1.64+MODEL_MATRIX[3].x))*(1.-smoothstep(42.,85.,-MODELVIEW_MATRIX[3].z));
}
void fragment(){
	float r=length(UV-.5)*2.;
	ALBEDO=vec3(.05,.81,1.);
	ALPHA=pulse*pow(max(0.,1.-r*r),3.)*.52;
}
