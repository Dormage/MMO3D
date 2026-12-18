shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, fog_disabled;
uniform sampler2D vapor : repeat_enable,filter_linear_mipmap;
varying float seed;
varying float fade;

void vertex() {
	vec3 base=MODEL_MATRIX[3].xyz;
	seed=INSTANCE_CUSTOM.y;
	float t=TIME+seed*3.;
	float s=INSTANCE_CUSTOM.x;
	float h=.94+.112*sin(t*7.7)+.057*sin(t*13.4);
	vec3 view=(VIEW_MATRIX*vec4(base,1.)).xyz;
	fade=1.-smoothstep(42.,68.,length(view));
	// Tilt toward the RPG camera so the tips still show above the coal bed.
	vec3 axis=normalize(VIEW_MATRIX[1].xyz+vec3(0.,.87,0.));
	float lift=(1.-UV.y)*1.92*h;
	vec3 local=axis*(lift-.056)+vec3(1.71*VERTEX.x+.074*lift*lift,0.,0.);
	POSITION=PROJECTION_MATRIX*vec4(view+local*s*step(.001,fade),1.);
}

void fragment() {
	float t=TIME+seed*7.81;
	vec2 q=vec2(UV.x-.5,1.-UV.y);
	float a=texture(vapor,vec2(q.x*.54+seed,q.y*.59-t*.43)).r;
	float b=texture(vapor,vec2(q.x*.96-t*.049,q.y*.46-t*.61)).g;
	float bend=(sin(q.y*5.7-t*7.)*.044+(a-.5)*.24)*q.y;
	float width=abs(q.x+bend)*2.65;
	float fire=.66-width-q.y*.887+(a-.5)*.544+(b-.5)*1.01;
	fire-=.27*(1.-smoothstep(.0,.13,q.y));
	float core=smoothstep(.15,.55,fire);
	vec3 heat=mix(vec3(1.26,.068,.001),vec3(1.91,.54,.016),smoothstep(-.06,.22,fire));
	ALBEDO=mix(heat,vec3(2.31,1.77,.57),core);
	ALPHA=fade*smoothstep(-.091,.02,fire)*smoothstep(.0,.044,q.y)*(1.-smoothstep(.81,1.,q.y));
}
