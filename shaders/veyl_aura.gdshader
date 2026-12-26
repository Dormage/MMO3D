shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled, cull_disabled;
// Flatten the second link batch into a soft pool of light around each link.
varying vec2 plane;
void vertex() {
	plane = normalize(VERTEX.xz)*smoothstep(.57,1.,length(VERTEX.xz));
	MODELVIEW_MATRIX = mat4(vec4(1.,0.,0.,0.),vec4(0.,1.,0.,0.),vec4(0.,0.,1.,0.),MODELVIEW_MATRIX[3]);
	VERTEX = vec3(plane*length(MODEL_MATRIX[0].xyz)*3.2,0.);
}
void fragment() {
	ALBEDO = vec3(.02,1.,.32);
	ALPHA = .14*(1.-smoothstep(.0,1.,length(plane)));
}
