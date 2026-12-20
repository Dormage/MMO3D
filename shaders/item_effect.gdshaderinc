// Adapted from the original client item_icon.frag. Shared by UI and loot billboards.
uniform int tier;
uniform vec4 tint : source_color;
uniform vec2 icon_size = vec2(48.0);

vec2 item_uv(vec2 coords) { return (coords - .5) / .9 + .5; }
vec4 item_art(vec4 base, vec2 coords) {
	vec2 uv = item_uv(coords);
	float edge = min(min(uv.x,1.-uv.x),min(uv.y,1.-uv.y));
	if (edge < 0.) base = vec4(0.);
	float strength = float(tier-1)/5.;
	float pulse = .65 + .35*sin(TIME*2.7);
	if (tier >= 2 && base.a > .01) {
		float band = 1.-smoothstep(0.,.075,abs((uv.x+uv.y)*.5-fract(TIME/2.6)));
		base.rgb += mix(vec3(1.),tint.rgb,.35)*band*(.10+strength*.24)*base.a;
		if (tier >= 3) {
			base.rgb += tint.rgb*(1.-smoothstep(.02,.36,edge))*pulse*(.08+strength*.18)*base.a;
		}
		if (tier >= 5) {
			vec2 pixel = floor(uv*max(icon_size,vec2(16.)));
			vec2 cell_id = floor(pixel/4.)+floor(TIME*1.4);
			float cell = fract(sin(dot(cell_id,vec2(127.1,311.7)))*43758.5453);
			float spark = step(.86,cell)*step(length(fract(pixel/4.)-.5),.22);
			base.rgb += mix(tint.rgb,vec3(1.),.55)*spark*pow(max(0.,sin(TIME*5.+cell*6.2831)),3.)*(.35+strength*.45)*base.a;
		}
	}
	// The old renderer drew a separate soft halo behind epic and higher art.
	if (tier >= 4) {
		float halo = (1.-smoothstep(.12,.56,length(coords-.5)))*pulse*.55;
		float alpha = base.a+halo*(1.-base.a);
		base.rgb = mix(tint.rgb,base.rgb,base.a/max(.001,alpha));
		base.a = alpha;
	}
	return base;
}
