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
	vec2 uv=d.xz/(1.+max(0.,d.y));
	float light=max(0.,dot(d,normalize(vec3(.44,.67,.55))));
	float a=texture(vapor,uv*vec2(1.7,2.4)-TIME*vec2(.0031,.0006)).r;
	float b=texture(vapor,uv*5.2-vec2(TIME*.006,.2)).g;
	float cloud=smoothstep(.43,.64,.65*a+.35*b);
	vec3 sky=mix(vec3(1.06,.899,.702),vec3(.207,.622,.966),smoothstep(.0,.52,d.y));
	sky=mix(sky,vec3(1.06,1.02,.985),cloud*.81);
	sky+=vec3(.983,.783,.456)*(.56*pow(light,34.)+1.6*smoothstep(.9982,.9988,light));
	// Distant sunlit foothills beyond the end of the town mesh.
	vec2 horizon=d.xz/max(length(d.xz),.01);
	float ridge=textureLod(vapor,horizon*.58,4.).r*.27+textureLod(vapor,horizon*1.9,3.).g*.048;
	float trees=textureLod(vapor,horizon*.88,4.).g*.125+textureLod(vapor,horizon*8.,2.).g*.025;
	sky=mix(sky,vec3(.462,.675,.806)+.19*(1.-smoothstep(-.12,.1,d.y)),1.-smoothstep(ridge-.121,ridge-.116,d.y));
	sky=mix(sky,vec3(.324,.561,.533)+.13*(1.-smoothstep(-.1,.05,d.y)),1.-smoothstep(trees-.093,trees-.084,d.y));
	ALBEDO=mix(sky,vec3(.931,.88,.696),smoothstep(-.02,.37,-d.y));
}
