shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
#include "res://shaders/depth_compat.gdshaderinc"
uniform sampler2D depth_map : hint_depth_texture,filter_nearest;
uniform sampler2D banks : filter_linear_mipmap,repeat_disable;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
#include "res://shaders/shoal.gdshaderinc"
uniform bool simple;
varying vec3 w;
void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
}

void fragment() {
	vec4 view=INV_PROJECTION_MATRIX*vec4(depth_to_ndc(SCREEN_UV,texture(depth_map,SCREEN_UV).r),1.);
	float depth=max(0.,VERTEX.z-view.z/view.w);
	vec2 p=w.xz;
	vec4 field=texture(banks,p/256.+.5);
	vec4 flow=texture(grain,p*.039+TIME*vec2(.004,.006));
	vec4 eddy=texture(grain,p.yx*.073+TIME*vec2(.003,-.012));
	vec2 warp=vec2(flow.r,eddy.r)-.5;
	vec2 q=p+warp*.45;
	float shore=smoothstep(.51,.89,field.b);
	// Reflections of the dark banks taper to brighter open pools.
	vec3 tint=mix(vec3(.124,.46,.39),vec3(.043,.235,.281),smoothstep(.06,1.31,depth));
	vec3 col=mix(tint,vec3(.064,.395,.393),shore*.86);
	col*=.76+.31*flow.r+.16*eddy.r-.48*field.g;
	float f=pow(clamp(1.-dot(VIEW,VIEW_MATRIX[1].xyz),0.,1.),3.);
	col=mix(col,vec3(.41,.656,.693),.8*f);
	float wave=q.x*2.7+q.y*4.6+eddy.r*6.3-TIME*1.45;
	float light=smoothstep(.885,.999,sin(wave))*smoothstep(.55,.84,flow.r);
	float lace=(1.-smoothstep(.013,.113,abs(depth-.078+warp.x*.082)))*smoothstep(.27,.76,eddy.r);
	col+=vec3(.61,.89,.76)*(.39*light+.43*lace);
	if(!simple) {
		float a=texture(grain,q*.053+TIME*vec2(.001,.007)).b;
		float b=texture(grain,q.yx*.057+TIME*vec2(.004,-.006)).b;
		float net=(1.-smoothstep(.05,.46,a))*(1.-smoothstep(.02,.58,b));
		col = shoal(col,p+warp*.13,depth,TIME);
		col+=vec3(.26,.71,.55)*net*(1.-smoothstep(.55,2.,depth));
		// Expanding rings where insects skim the water.
		vec2 cell=floor(p*.226);
		float phase=fract(sin(dot(cell,vec2(23.37,7.83)))*857.);
		float t=fract(TIME*.282+phase);
		float r=length(fract(p*.226)-vec2(.34+.37*phase,.46)+warp*.012);
		float ring=1.-smoothstep(.002,.012,abs(r-t*.315));
		col+=vec3(.4,.8,.71)*ring*(1.-t)*smoothstep(.4,.87,phase)*smoothstep(.0,.13,t);
		// Broken wakes roll out from the paddles on the sluice axle.
		vec2 delta=q-vec2(78.9284,33.2981);
		if (dot(delta,delta)<22.) {
			float d=length(delta*vec2(.85,1.05))+.37*warp.x;
			float wake=.5+.5*sin(d*9.-TIME*5.+eddy.r*2.7);
			float froth=smoothstep(.35,.76,flow.r+.32*wake-.16*a);
			col+=vec3(.55,.87,.79)*froth*(1.-smoothstep(.93,3.8,d));
		}
	}
	ALBEDO=col;
	ALPHA=mix(.56,.974,smoothstep(.01,.74,depth));
}
