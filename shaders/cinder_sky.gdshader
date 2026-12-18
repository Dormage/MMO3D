shader_type spatial;
render_mode unshaded, cull_front, fog_disabled, depth_draw_never;
uniform sampler2D vapor : repeat_enable,filter_linear_mipmap;
varying vec3 ray;
void vertex() {
	ray=VERTEX;
	POSITION=PROJECTION_MATRIX*vec4(mat3(VIEW_MATRIX)*VERTEX,1.);
}
void fragment() {
	vec3 d=normalize(ray);
	vec2 uv=d.xz/(1.+max(0.,d.y));
	float clouds=texture(vapor,uv*vec2(.82,1.56)-TIME*vec2(.0018,.0006)).r;
	clouds=mix(clouds,texture(vapor,uv*2.7+vec2(-TIME*.0029,.5)).r,.27);
	float moon=max(0.,dot(d,normalize(vec3(-.44,.324,-.93))));
	vec3 sky=mix(vec3(.49,.207,.185),vec3(.049,.064,.128),smoothstep(-.046,.39,d.y));
	sky+=vec3(.944,.692,.37)*(.58*pow(moon,34.)+1.81*smoothstep(.9976,.998,moon));
	ALBEDO=mix(sky,vec3(.122,.107,.166),.88*smoothstep(.32,.888,clouds));
}
