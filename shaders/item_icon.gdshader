shader_type canvas_item;
render_mode unshaded;
// Godot adaptation of client/assets/shaders/item_icon.frag.
uniform int tier;
uniform vec4 tint : source_color;
uniform float offset;
float hash(vec2 p) {
	return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);
}
void fragment() {
	vec2 uv=(UV-.5)*1.22+.5;
	vec4 base=texture(TEXTURE,uv);
	float t=TIME+offset;
	float pulse=.65+.35*sin(t*2.7);
	float strength=float(tier-1)/5.;
	if(tier>=2) {
		float diagonal=(uv.x+uv.y)*.5;
		float band=1.-smoothstep(0.,.084,abs(diagonal-fract(t/2.6)));
		base.rgb+=mix(vec3(1.),tint.rgb,.35)*band*(.26+strength*.38);
	}
	if(tier>=3) {
		vec2 edge=min(uv,1.-uv);
		base.rgb+=tint.rgb*(1.-smoothstep(.02,.46,min(edge.x,edge.y)))*pulse*(.12+strength*.33);
		float glow=0.;
		for(int j=0;j<8;j++){
			vec2 dir=vec2(cos(float(j)*.7854),sin(float(j)*.7854));
			glow+=texture(TEXTURE,uv+dir*.043).a*.125;
			if(tier>=4) glow+=texture(TEXTURE,uv+dir*.092).a*.07;
		}
		float outer=min(1.,glow*(.66+strength)*pulse);
		base.rgb=mix(tint.rgb*1.52,base.rgb,base.a);
		base.a=max(base.a,outer);
	}
	if(tier>=5) {
		vec2 pixel=floor(uv*48.);
		float cell=hash(floor(pixel/4.)+floor(t*1.4));
		float spark=step(.78,cell)*step(length(fract(pixel/4.)-.5),.26);
		base.rgb+=mix(tint.rgb,vec3(1.),.66)*spark*pow(max(0.,sin(t*5.+cell*6.2831)),3.);
	}
	COLOR=base;
}
