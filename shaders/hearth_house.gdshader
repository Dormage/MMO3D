shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
uniform sampler2D atlas : source_color, repeat_enable, filter_linear_mipmap;
uniform sampler2D cloud : repeat_enable, filter_linear_mipmap;
uniform vec3 plaster = vec3(1.);
varying vec3 w;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
}
void fragment() {
	if(!FRONT_FACING) NORMAL=-NORMAL;
	vec3 n=mat3(INV_VIEW_MATRIX)*NORMAL;
	vec3 c=texture(atlas,UV).rgb;
	vec2 p=abs(n.y)>.58?w.xz:vec2(abs(n.z)>.65?w.x:w.z,w.y);
	vec3 grain=texture(cloud,p*.277).rgb;
	float cream=smoothstep(.49,.8,c.r)*smoothstep(.33,.63,c.g);
	c*=mix(vec3(1.),plaster,cream);
	c*=.935+.15*grain.g;
	float roof=smoothstep(.4,.6,n.y)*smoothstep(2.,3.2,w.y);
	float eave=smoothstep(.0,1.7,w.y+.52*(grain.g-.5));
	c*=.66+.34*eave;
	c=mix(c,c*vec3(1.2,1.02,.92)+vec3(.031,.01,.015),roof);
	ALBEDO=c;
	EMISSION=c*vec3(.133,.14,.164)+vec3(.027,.024,.023);
	ROUGHNESS=.86;
}
