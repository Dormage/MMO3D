shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
uniform sampler2D cloud : repeat_enable, filter_linear_mipmap;
uniform float age;
varying flat vec2 plume;
void vertex(){
	float t=max(0.,age-.19*INSTANCE_CUSTOM.x);
	float s=INSTANCE_CUSTOM.y;
	float a=INSTANCE_CUSTOM.z;
	float steam=smoothstep(.22,1.5,t);
	vec4 view=VIEW_MATRIX*MODEL_MATRIX[3];
	vec2 size=vec2(2.62+1.3*steam,4.66+1.13*sin(a)+2.2*steam);
	view.xy+=(VERTEX.xy*size+vec2(.65*sin(a)*steam,.38*size.y+.61*steam))*s;
	POSITION=PROJECTION_MATRIX*view;
	plume=vec2(t,a);
}
void fragment(){
	float t=plume.x;
	vec2 q=vec2(UV.x*2.-1.,1.-UV.y);
	float n=texture(cloud,vec2(q.x*.26+plume.y,q.y*.39-t*.59)).g;
	float m=texture(cloud,q*.83+vec2(t*.06,-t*.86)).r;
	float up=smoothstep(0.,.16,t)*(1.-smoothstep(.26,1.19,t));
	float gas=smoothstep(.18,.63,t)*(1.-smoothstep(1.1,2.77,t));
	float jet=abs(q.x+.34*(m-.5)+.19*sin(q.y*9.+plume.y)*q.y);
	float core=1.-smoothstep(.02,.43,jet+.38*q.y+.19*(1.-n)-.31*up);
	float fire=core*up*(1.-smoothstep(.27,.96,q.y+.32*(.5-m)));
	float ash=gas*smoothstep(.24,.79,n+.47*m-dot(q-vec2(0.,.6),q-vec2(0.,.6)));
	vec3 c=mix(vec3(.063,.033,.059),vec3(.55,.28,.16),n*n);
	ALBEDO=mix(c,vec3(2.,.09,.009)+vec3(.76,1.15,.31)*core*core,smoothstep(.01,.46,fire));
	ALPHA=max(.82*ash,fire*1.25)*smoothstep(.02,.14,q.y)*(1.-smoothstep(.74,1.,max(abs(q.x),q.y)));
}
