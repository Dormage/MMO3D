shader_type spatial;
render_mode unshaded, cull_front, fog_disabled, depth_draw_never;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
varying vec3 ray;

void vertex() {
	ray=VERTEX;
	POSITION=PROJECTION_MATRIX*vec4(mat3(VIEW_MATRIX)*VERTEX,1.);
}

void fragment() {
	vec3 d=normalize(ray);
	float sky=smoothstep(-.026,.45,d.y);
	vec3 haze=mix(vec3(.968,.578,.323),vec3(.208,.185,.411),sky);
	vec2 cloud=d.xz/(1.3+max(0.,d.y));
	float wind=textureLod(grain,cloud*vec2(.34,.58)+vec2(TIME*.0017,.12),3.).r;
	float veil=textureLod(grain,cloud*vec2(.79,1.12)+vec2(TIME*.004,.02),2.).r;
	haze+=vec3(.234,.157,.171)*smoothstep(.42,.82,wind*.72+veil*.43);
	float sun=max(0.,dot(d,normalize(vec3(-.34,.255,-1.))));
	ALBEDO=haze+vec3(1.,.616,.269)*(pow(sun,21.)*.53+smoothstep(.99876,.999,sun));
}
