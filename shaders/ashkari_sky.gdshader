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
	float t=TIME;
	vec2 uv=d.xz/(1.1+max(0.,d.y));
	float clouds=texture(vapor,uv*vec2(.59,1.21)-t*vec2(.0022,.0007)).r;
	float sun=max(0.,dot(d,normalize(vec3(-.54,.309,-.86))));
	vec3 sky=mix(vec3(.923,.661,.436),vec3(.16,.396,.61),smoothstep(-.044,.56,d.y));
	sky=mix(sky,vec3(.998,.864,.674),.784*smoothstep(.27,.86,clouds));
	ALBEDO=sky+vec3(.644,.362,.172)*pow(sun,16.)+vec3(1.,.802,.4)*smoothstep(.998,.9983,sun);
}
