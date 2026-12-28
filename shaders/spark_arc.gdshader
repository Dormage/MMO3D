shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// Jagged current. The instance's X axis runs from start to end and its Y axis is
// how far the middle bows out. INSTANCE_CUSTOM: half width, seed, jitter in metres.
varying flat float power;
varying float along;

float hash(float n) { return fract(sin(n*91.345)*47453.5453)*2.0-1.0; }
vec3 path(mat4 m, float u, vec4 info) {
	float knot = floor(u*8.0+.5);
	vec3 off = vec3(hash(knot+info.y*13.0),hash(knot*1.7+info.y*7.0+4.0),hash(knot*2.3+info.y*5.0+9.0));
	float calm = sin(3.14159*clamp(knot/8.0,0.0,1.0));
	return m[3].xyz+m[0].xyz*u+m[1].xyz*sin(3.14159*u)+off*info.z*min(1.0,calm*2.0);
}
void vertex() {
	power = COLOR.a;
	float u = UV.x;
	along = u;
	// Straight runs between eight knots.
	float a = floor(u*8.0)/8.0, b = min(1.0,a+.125);
	vec3 pa = path(MODEL_MATRIX,a,INSTANCE_CUSTOM), pb = path(MODEL_MATRIX,b,INSTANCE_CUSTOM);
	vec3 p = mix(pa,pb,clamp((u-a)*8.0,0.0,1.0));
	vec3 way = MODEL_MATRIX[0].xyz;
	vec3 side = normalize(cross(way,CAMERA_POSITION_WORLD-p)+vec3(.00001));
	p += side*(UV.y*2.0-1.0)*INSTANCE_CUSTOM.x*2.2*(1.0-.6*pow(abs(u*2.0-1.0),3.0));
	VERTEX = (inverse(MODEL_MATRIX)*vec4(p,1.0)).xyz;
}
void fragment() {
	float v = abs(UV.y*2.0-1.0);
	float core = 1.0-smoothstep(.12,.38,v);
	float glow = pow(1.0-v,2.0);
	ALBEDO = (mix(COLOR.rgb,vec3(1.0),.55)*core*.95+COLOR.rgb*glow*.9)*power;
	ALPHA = clamp((core+glow*.5)*power,0.0,1.0);
}
