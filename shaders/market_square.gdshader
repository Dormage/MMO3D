shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D atlas : source_color, filter_linear_mipmap, repeat_enable;
uniform vec4 tint : source_color;
uniform bool painted;
varying vec2 world;
void vertex() { world = (MODEL_MATRIX * vec4(VERTEX,1.0)).xz; }
void fragment() {
	vec3 base = texture(atlas,UV).rgb * tint.rgb * (painted ? COLOR.rgb : vec3(1.0));
	// Staggered limestone setts and slate compass in the trading square.
	vec2 p = world - vec2(-1.65,7.25);
	float r = length(p);
	vec2 grid = world * vec2(1.65,2.95);
	grid.x += 0.5*mod(floor(grid.y),2.0);
	float pick = fract(dot(floor(grid),vec2(0.618,0.371)));
	float edge = max(abs(fract(grid.x)-0.5),abs(fract(grid.y)-0.5));
	float joint = smoothstep(0.415,0.50,edge);
	vec3 stone = vec3(0.51,0.41,0.325)*(0.78+0.25*pick-0.25*joint);
	float plaza = 1.0-smoothstep(4.5,7.3,r);
	base = mix(base,stone*(0.76+0.56*base.r),0.87*plaza);
	if (r < 1.82) {
		vec2 q = abs(p);
		float cardinal = max(q.x,q.y)+4.1*min(q.x,q.y);
		float diagonal = (q.x+q.y+4.8*abs(q.x-q.y))*0.92;
		float star = 1.0-smoothstep(1.22,1.38,min(cardinal,diagonal));
		float rim = 1.0-smoothstep(0.12,0.15,abs(r-1.58));
		float trim = 1.0-smoothstep(0.02,0.045,abs(r-1.57));
		vec3 inlay = mix(vec3(0.075,0.133,0.16),vec3(0.78,0.47,0.125),max(trim,1.0-smoothstep(.18,.22,r)));
		base = mix(base,inlay*(0.68+0.6*base.r),max(star,rim)*0.92);
	}
	ALBEDO = base;
	ROUGHNESS = 0.89;
}
