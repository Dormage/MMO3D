shader_type spatial;
render_mode unshaded;
varying float height;
void vertex() {
	height = (MODEL_MATRIX * vec4(VERTEX,1.0)).y;
}
void fragment() {
	vec3 facet = normalize(cross(dFdx(VERTEX),dFdy(VERTEX)));
	float rim = pow(1.0-abs(dot(facet,VIEW)),2.0);
	float flash = pow(max(0.0,sin(height*2.7-TIME*1.65)),12.0);
	float light = clamp(0.42+facet.x*0.39+facet.y*0.29+flash*0.23,0.0,1.0);
	ALBEDO = mix(vec3(0.13,0.045,0.53),vec3(0.09,0.92,1.0),light)+rim*vec3(0.46,0.81,0.94);
}
