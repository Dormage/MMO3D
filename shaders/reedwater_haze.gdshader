shader_type spatial;
render_mode unshaded, cull_front, fog_disabled, depth_draw_never;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
varying vec3 ray;
void vertex() {
	ray=VERTEX;
	POSITION=PROJECTION_MATRIX*vec4(mat3(VIEW_MATRIX)*VERTEX,1.);
}

void fragment() {
	vec3 d=normalize(ray);
	vec2 uv=d.xz/(1.13+max(0.,d.y));
	float clouds=texture(vapor,uv*.58+TIME*vec2(.0022,.0007)).r;
	float light=pow(max(0.,dot(d,normalize(vec3(.37,.28,-1.)))),12.);
	vec3 mist=mix(vec3(.348,.595,.63),vec3(.236,.214,.435),smoothstep(.0,.56,d.y));
	mist+=vec3(.41,.309,.216)*light;
	ALBEDO=mist+vec3(.147,.104,.177)*smoothstep(.3,.78,clouds);
}
