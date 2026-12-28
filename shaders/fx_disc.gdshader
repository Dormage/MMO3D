shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// Flat magic drawn on a square: INSTANCE_CUSTOM = kind, turn, detail, seed.
// 0 shock ring, 1 sigil, 2 soft glow, 3 star burst, 4 clock face, 5 crescent blade,
// 6 snowflake, 7 swirl, 8 eye.
varying flat vec4 info;
varying flat vec4 hue;

float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f*f*(3.0-2.0*f);
	return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);
}
float edge(float d, float w) { return 1.0-smoothstep(w*.35,w,abs(d)); }
float bar(vec2 p, vec2 to, float w) {
	float u = clamp(dot(p,to)/dot(to,to),0.0,1.0);
	return 1.0-smoothstep(w*.4,w,length(p-to*u));
}
void vertex() { info = INSTANCE_CUSTOM; hue = COLOR; }
void fragment() {
	vec2 p = UV*2.0-1.0;
	float r = length(p), a = atan(p.y,p.x+.00001), t = info.y;
	float line = 0.0, soft = 0.0;
	int kind = int(info.x+.5);
	if (kind == 0) {
		float torn = .55+.75*noise(vec2(a*3.0+info.w*9.0,r*4.0));
		line = edge(r-.9,.035+.09*info.z)*torn;
		soft = smoothstep(.9-.5*info.z,.9,r)*(1.0-smoothstep(.9,1.0,r))*.5*torn;
	} else if (kind == 1) {
		float n = max(3.0,info.z);
		line = edge(r-.93,.022)+edge(r-.80,.014)+edge(r-.40,.014);
		float s = 6.28318/n;
		for (int k = 0; k < 2; k++) {
			float b = mod(a+t*(k == 0 ? 1.0 : -1.0)+s*.5,s)-s*.5;
			line += edge(r*cos(b)-.80*cos(s*.5),.018)*step(r,.81);
		}
		float runes = step(.45,noise(vec2(floor((a+t)*9.0)*3.7+info.w,floor(r*30.0))));
		line += runes*smoothstep(.82,.835,r)*(1.0-smoothstep(.895,.91,r))*.7;
		soft = (1.0-r)*.22;
	} else if (kind == 2) {
		soft = pow(max(0.0,1.0-r),1.6);
	} else if (kind == 3) {
		float rays = pow(noise(vec2((a/6.28318+.5)*info.z*4.0,info.w*17.0)),3.0)*2.4;
		soft = max(0.0,rays-r*1.3)*(1.0-smoothstep(.8,1.0,r));
		line = pow(max(0.0,1.0-r*2.4),2.0);
	} else if (kind == 4) {
		line = edge(r-.95,.022)+edge(r-.72,.012);
		float s = 6.28318/12.0;
		float b = mod(a+s*.5,s)-s*.5;
		line += edge(b*r,.028)*smoothstep(.74,.76,r)*(1.0-smoothstep(.90,.92,r));
		float m = -1.5708+t*6.28318, h = -1.5708+t*.5236+info.w;
		line += bar(p,vec2(cos(m),sin(m))*.70,.045)+bar(p,vec2(cos(h),sin(h))*.44,.07)+1.0-smoothstep(.05,.09,r);
		float swept = mod(a+1.5708+6.28318,6.28318)/6.28318;
		soft = .16*(1.0-smoothstep(.9,.95,r))+.30*step(swept,fract(t+.0001))*(1.0-smoothstep(.70,.72,r))*step(.0,t);
	} else if (kind == 5) {
		float cut = length(p-vec2(0.0,-.42));
		float moon = (1.0-smoothstep(.93,.96,r))*smoothstep(.80,.98,cut);
		line = moon*smoothstep(.74,.93,r);
		soft = moon*(.55+.6*noise(vec2(a*6.0,r*9.0-t*6.0)));
	} else if (kind == 6) {
		float s = 6.28318/6.0;
		float b = abs(mod(a+t+s*.5,s)-s*.5);
		vec2 q = vec2(cos(b),sin(b))*r;
		line = edge(q.y,.022)*step(q.x,.95);
		for (int k = 1; k < 5; k++) {
			float x = float(k)*.2;
			vec2 w = q-vec2(x,0.0);
			line += bar(w,vec2(.13,.20)*(1.15-x*.7),.02);
		}
		line += edge(r-.97,.02);
		soft = .16*(1.0-smoothstep(.9,1.0,r));
	} else if (kind == 7) {
		float n = noise(vec2(a*2.0+r*7.0-t*3.0,r*5.0-t));
		float arm = pow(.5+.5*sin(a*info.z+r*9.0-t*6.28318),3.0);
		soft = arm*(1.0-smoothstep(.55,1.0,r))*smoothstep(0.0,.15,r)*(.6+.8*n);
		line = arm*arm*.35*(1.0-smoothstep(.5,.9,r));
	} else {
		float lid = 1.0-smoothstep(.0,.05,abs(p.y)-.55*info.z*(1.0-p.x*p.x));
		line = lid*(edge(r-.42,.04)+1.0-smoothstep(.02,.05,length(p*vec2(4.5,1.0))-.34))+edge(abs(p.y)-.55*info.z*(1.0-p.x*p.x),.035)*step(abs(p.x),1.0);
		soft = lid*.35*(1.0-r);
	}
	line = min(line,1.4)*hue.a;
	soft *= hue.a;
	ALBEDO = mix(hue.rgb,vec3(1.0),.12)*line*.8+hue.rgb*(soft*1.1+line*.35);
	ALPHA = clamp(line*.95+soft*.85,0.0,1.0);
}
