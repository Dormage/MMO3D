shader_type canvas_item;
render_mode unshaded;
// The place a hero is in, out of focus behind them. Picking another hero
// fades one place into the next.
uniform sampler2D before : source_color, repeat_disable, filter_linear_mipmap;
uniform sampler2D place : source_color, repeat_disable, filter_linear_mipmap;
// The moving view of a city, once its first frame is there.
uniform sampler2D film : source_color, repeat_disable, filter_linear;
uniform float moving = 0.0;
uniform float turn = 1.0;
uniform vec2 extent = vec2(1600.,900.);
uniform float stage_x = .5;

vec3 soft(sampler2D art, vec2 uv, float lod) {
	vec3 sum = textureLod(art,uv,lod).rgb*2.;
	for (int i=0;i<8;i++) {
		float a = float(i)*.7854;
		sum += textureLod(art,uv+vec2(cos(a),sin(a)*1.78)*.0045,lod).rgb;
	}
	return sum*.1;
}

float mote(vec2 p, float scale, float speed) {
	p = p*scale+vec2(sin(TIME*.13+p.y*2.)*.35,TIME*speed);
	vec2 cell = floor(p);
	float seed = fract(sin(dot(cell,vec2(17.3,93.1)))*2555.);
	vec2 at = vec2(.25)+.5*vec2(seed,fract(seed*37.));
	float glow = smoothstep(.07,0.,length(fract(p)-at));
	return glow*step(.8,seed)*(.55+.45*sin(TIME*(1.+seed)+seed*80.));
}

void fragment() {
	float ratio = extent.x/extent.y;
	// Cover the screen, with a slow drift.
	vec2 fit = ratio>1.7778 ? vec2(1.,1.7778/ratio) : vec2(ratio/1.7778,1.);
	vec2 drift = vec2(sin(TIME*.05),cos(TIME*.041))*.012;
	vec2 uv = .5+(UV-.5)*fit*.94+drift;
	float blend = smoothstep(0.,1.,turn);
	float haze = sin(blend*3.14159);
	float lod = .9+3.*haze;
	vec3 col = blend<1. ? mix(soft(before,uv,lod),soft(place,uv,lod),blend) : soft(place,uv,lod);
	if (moving>0.) col = mix(col,texture(film,uv).rgb,moving*blend);
	vec2 p = vec2((UV.x-stage_x)*ratio,UV.y-.5);
	// Light on the hero, dusk around the panels.
	float pool = exp(-3.4*dot(p*vec2(1.,.72),p*vec2(1.,.72)));
	col *= mix(vec3(.25,.235,.33),vec3(.8,.78,.8),pool);
	float shaft = smoothstep(.34,0.,abs(p.x+p.y*.16)/(1.+.8*UV.y))*(1.-UV.y*.72);
	col += vec3(1.,.82,.52)*shaft*.13;
	col *= 1.-.55*smoothstep(.72,1.,UV.y);
	vec2 dust = vec2(UV.x*ratio,UV.y);
	col += vec3(1.,.79,.42)*(mote(dust,9.,.11)*.75+mote(dust+4.7,15.,.07)*.45)*(.35+pool);
	COLOR = vec4(col+vec3(.10,.07,.03)*haze,1.);
}
