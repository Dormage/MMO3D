shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
uniform sampler2D cloud : repeat_enable, filter_linear_mipmap;
uniform float age;
varying flat vec2 spirit;
void vertex(){
	float t=clamp((age-INSTANCE_CUSTOM.x)/INSTANCE_CUSTOM.y,0.,1.);
	float s=INSTANCE_CUSTOM.z;
	float turn=INSTANCE_CUSTOM.w;
	vec3 pos=MODEL_MATRIX[3].xyz;
	pos.xz+=vec2(sin(turn+5.*t),cos(turn+4.*t))*t*.68;
	pos.y+=s*(.41*smoothstep(.0,.22,t)+1.61*t*t);
	vec4 view=VIEW_MATRIX*vec4(pos,1.);
	view.xy+=VERTEX.xy*s*vec2(2.35,1.9+3.4*t);
	POSITION=PROJECTION_MATRIX*view;
	spirit=vec2(t,turn);
}
void fragment(){
	float t=spirit.x;
	vec2 q=UV*2.-1.;
	float n=texture(cloud,UV*.43+vec2(spirit.y,t*.61)).r;
	q.x+=.22*sin(4.*q.y+7.*t+spirit.y)*(1.-q.x*q.x);
	float wisp=smoothstep(.08,.76,1.56*n-dot(q,q)*.76);
	ALBEDO=mix(vec3(.002,.002,.006),vec3(.14,.15,.19),smoothstep(.53,.82,n));
	ALPHA=.69*wisp*(1.-smoothstep(.7,1.,max(abs(q.x),abs(q.y))))*smoothstep(.0,.21,t)*(1.-smoothstep(.5,1.,t));
}
