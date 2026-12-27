shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;
uniform vec4 discharge = vec4(0.);
uniform vec4 prism_discharge = vec4(0.);
uniform float prism_height;
uniform float height;
varying vec3 world;
void vertex() {
	world=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
}
vec3 current(vec4 pulse, float base, vec3 normal, vec3 view, bool violet) {
	if (pulse.z<=0.) return vec3(0.);
	vec2 p=world.xz-pulse.xy;
	float r=length(p)/pulse.z;
	float t=pulse.w;
	float h=max(0.,world.y-base);
	float front=t*2.12-r-.075*h;
	float active_zone=smoothstep(.0,.13,front)*(1.-smoothstep(.66,1.,r))*(1.-smoothstep(1.85,3.8,t));
	float x=dot(p,vec2(.65,.42))+.21*h+.116*sin(h*5.7+t*3.)+.042*sin(h*21.+t*9.);
	float wire=exp(-32.*abs(fract(x)-.5));
	float rim=pow(1.-abs(dot(normal,view)),2.);
	float spark=pow(.5+.5*cos(3.2*h-t*13.+x),3.);
	vec3 color=vec3(.055,.29,1.)*(.25+rim+.49*spark)+vec3(.39,.89,1.35)*wire*(.6+spark);
	if (violet) color=vec3(.49,.025,1.2)*(.25+rim+.49*spark)+vec3(.87,.41,1.59)*wire*(.6+spark);
	return color*active_zone;
}
void fragment() {
	ALBEDO=current(discharge,height,NORMAL,VIEW,false)+current(prism_discharge,prism_height,NORMAL,VIEW,true);
	ALPHA=1.;
}
