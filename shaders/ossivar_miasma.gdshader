shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
uniform float age;
varying flat vec3 cloud;

void vertex() {
	float seed = INSTANCE_CUSTOM.x;
	float size = INSTANCE_CUSTOM.y;
	float t = clamp((age-.34-1.08*INSTANCE_CUSTOM.z)/(2.22+INSTANCE_CUSTOM.w),0.,1.);
	float curl = seed*TAU+t*5.;
	vec3 pos = MODEL_MATRIX[3].xyz;
	pos.xz += t*vec2(.65*sin(curl)+1.08*t, .57*cos(curl));
	pos.y += size*(.22+2.39*t*t+2.14*t);
	vec4 view = VIEW_MATRIX*vec4(pos,1.);
	view.xy += VERTEX.xy*size*vec2(1.34+1.97*t,1.64+2.94*t);
	POSITION = PROJECTION_MATRIX*view;
	cloud = vec3(seed,t,smoothstep(.0,.17,t)*(1.-smoothstep(.42,1.,t)));
}

void fragment() {
	if (cloud.z<.002) discard;
	vec2 q = UV*2.-1.;
	float t = cloud.y;
	vec2 st = UV*vec2(.34,.48)+vec2(cloud.x,cloud.x*2.+t*.75);
	float vapor_noise = texture(vapor,st).r*.68+texture(vapor,st*2.7+vec2(.22*t,0.)).g*.32;
	q.x += .20*sin(q.y*4.+t*7.+cloud.x*TAU)*(1.-q.x*q.x);
	float haze = 1.-smoothstep(.58,1.,max(abs(q.x),abs(q.y)));
	float f = vapor_noise*1.52-dot(q,q)*.74;
	ALBEDO = mix(vec3(.015,.081,.013),vec3(.36,1.05,.048),smoothstep(.18,.84,vapor_noise+.12*q.y));
	ALPHA = .79*cloud.z*haze*smoothstep(.04,.77,f);
}
