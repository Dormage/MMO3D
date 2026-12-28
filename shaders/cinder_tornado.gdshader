shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// One wall of Cindermaw's tornado. UV.y runs from the ground to the top. `rise`
// is how far it has climbed, `leave` how far its foot has left the ground.
// Premultiplied, so dust can darken the scene while embers light it.
uniform vec3 dust : source_color;
uniform vec3 ember : source_color;
uniform vec3 hot : source_color;
uniform float rise;
uniform float leave;
uniform float power;
uniform float flow;
uniform float layer;

void vertex() {
	float y = UV.y;
	float a = UV.x*6.283185;
	// Same curve as girth() in cindermaw_brawl.gd.
	float wide = (.6+1.75*pow(y,.6))*mix(1.0,.78,layer)*(1.0+.12*leave);
	wide *= 1.0+.045*sin(a*2.0+flow*9.0+y*7.0)+.03*sin(a*5.0-flow*13.0+y*11.0);
	vec2 sway = .13*y*vec2(sin(flow*7.0+y*4.0),cos(flow*6.0+y*3.5));
	VERTEX = vec3(cos(a)*wide+sway.x,y*4.1,sin(a)*wide+sway.y);
}

float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
// Value noise that repeats around the funnel.
float noise(vec2 p, float period) {
	vec2 i = floor(p), f = fract(p);
	f = f*f*(3.0-2.0*f);
	float x0 = mod(i.x,period), x1 = mod(i.x+1.0,period);
	return mix(mix(hash(vec2(x0,i.y)),hash(vec2(x1,i.y)),f.x),
		mix(hash(vec2(x0,i.y+1.0)),hash(vec2(x1,i.y+1.0)),f.x),f.y);
}

void fragment() {
	float y = UV.y;
	// Upper air turns more slowly, so the bands shear into a spiral.
	float x = UV.x+flow*(1.0+.35*layer)*(1.0-.25*y)+y*(.55+.3*layer);
	float streak = noise(vec2(x*7.0,y*13.0-flow*1.4+layer*9.0),7.0);
	streak = .62*streak+.38*noise(vec2(x*15.0,y*34.0-flow*2.6),15.0);
	float band = smoothstep(.40,.72,streak);
	float line = smoothstep(.66,.80,streak);
	float top = 1.0-smoothstep(rise*.72,rise*1.02+.001,y+.10*(streak-.5));
	float high = 1.0-smoothstep(.62,1.0,y);
	float foot = smoothstep(leave*.95-.06,leave*1.05+.03,y+.12*(streak-.5));
	float body = top*high*foot*power;
	float facing = abs(dot(normalize(NORMAL),normalize(VIEW)));
	float wall = mix(1.0,.6,smoothstep(.25,.95,facing));
	// Thin out where the wall turns edge-on, or it reads as glass.
	body *= smoothstep(.02,.38,facing);
	float cover = body*wall*(.20+.75*band);
	float fire = body*line*(1.0-.75*y)*mix(.75,1.0,layer);
	vec3 shade = dust*mix(.5,1.25,band);
	ALBEDO = shade*cover+mix(ember,hot,smoothstep(.78,.92,streak)*.8)*fire*1.2;
	ALPHA = clamp(cover+.35*fire,0.0,.9);
}
