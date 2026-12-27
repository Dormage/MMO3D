shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, skip_vertex_transform, shadows_disabled, fog_disabled;
// One quad per piece. Motion is a function of its birth, so the script writes
// an instance once and never touches it again. See hit_fx.gd for the layout.
uniform float clock;
varying flat vec4 info; // kind, age 0..1, seed, stretch
varying vec4 paint;

void vertex() {
	vec3 v = MODEL_MATRIX[0].xyz;
	vec3 time = MODEL_MATRIX[1].xyz; // birth, life, size
	vec3 more = MODEL_MATRIX[2].xyz; // kind, two spare
	vec3 p = MODEL_MATRIX[3].xyz;
	float age = clock - time.x;
	float t = age / max(time.y,0.001);
	vec2 q = VERTEX.xy;
	paint = COLOR;
	info = vec4(more.x,t,COLOR.a,more.y);
	if (t < 0.0 || t >= 1.0) {
		VERTEX = vec3(0.0);
	} else if (more.x > 6.5) {
		// Enchanted hits. Keep a tapered light trail behind each flying mote.
		bool shield = more.x > 9.5;
		bool metal = more.x > 8.5 && !shield;
		bool wave = more.x > 7.5 && more.x < 8.5;
		float friction = metal ? 7.0 : 5.3;
		float gravity = metal ? 14.0 : 5.6;
		float drag = exp(-friction * age);
		vec3 at = (wave || shield) ? p : p + v * ((1.0-drag)/friction) - vec3(0.,.5*gravity*age*age,0.);
		vec3 c = (VIEW_MATRIX * vec4(at,1.)).xyz;
		c *= max(0.5, 1.-more.y/max(length(c),1.));
		info.w = more.z;
		if (shield) {
			float snap = .74 + .26*smoothstep(0.,.16,t) + .11*sin(6.28*t)*(1.-t);
			VERTEX = c + vec3(q*time.z*snap,0.);
		} else if (wave) {
			VERTEX = c + vec3(q*time.z, 0.);
		} else {
			vec2 speed = (VIEW_MATRIX * vec4(v*drag-vec3(0.,gravity*age,0.),0.)).xy;
			vec2 dir = normalize(speed+vec2(.00001,0.));
			float width = time.z*(1.-.52*t);
			float tail = min(metal ? .86 : .55,length(speed)*(metal ? .067 : .043))*(1.-t);
			VERTEX = c + vec3(dir*(q.y*(width+.5*tail)-.5*tail) + vec2(-dir.y,dir.x)*q.x*width,0.);
		}
	} else if (more.x < 1.5) {
		// Streaks and droplets fly with drag and gravity.
		bool drop = more.x > 0.5;
		float drag = drop ? 3.2 : 6.5;
		float pull = drop ? 13.0 : 5.0;
		vec3 at = p + v * (1.0 - exp(-drag * age)) / drag - vec3(0.0,0.5 * pull * age * age,0.0);
		vec3 speed = v * exp(-drag * age) - vec3(0.0,pull * age,0.0);
		vec3 c = (VIEW_MATRIX * vec4(at,1.0)).xyz;
		vec2 dir = (VIEW_MATRIX * vec4(speed,0.0)).xy;
		dir = length(dir) > 0.001 ? normalize(dir) : vec2(0.0,1.0);
		float width = time.z * (1.0 - 0.55 * t);
		float length_ = width * (drop ? 1.35 : 1.0) + length(speed) * more.y * (1.0 - t);
		VERTEX = c + vec3(dir * q.y * length_ + vec2(-dir.y,dir.x) * q.x * width,0.0);
	} else if (more.x < 3.5) {
		// Star burst and crescent face the camera, just in front of the body.
		vec3 c = (VIEW_MATRIX * vec4(p,1.0)).xyz;
		c *= max(0.5,1.0 - more.y / max(length(c),1.0));
		vec2 dir = (VIEW_MATRIX * vec4(v,0.0)).xy;
		dir = length(dir) > 0.001 ? normalize(dir) : vec2(0.0,1.0);
		float grow = 1.0 - pow(1.0 - t,3.0);
		float size = time.z * (more.x < 2.5 ? 0.45 + 0.75 * grow : 0.8 + 0.3 * grow);
		VERTEX = c + vec3((dir * q.y + vec2(-dir.y,dir.x) * q.x) * size,0.0);
	} else {
		// Marks lie on the ground. The normal's x and z are in the spares.
		vec3 n = vec3(more.y,sqrt(max(0.0,1.0 - more.y * more.y - more.z * more.z)),more.z);
		vec3 a = normalize(v - n * dot(v,n));
		VERTEX = (VIEW_MATRIX * vec4(p + n * 0.045 + (a * q.y + cross(n,a) * q.x) * time.z,1.0)).xyz;
	}
	UV = q;
}

float hash(float n) { return fract(sin(n * 91.7) * 4375.5); }

void fragment() {
	float kind = info.x;
	float t = info.y;
	vec2 p = UV;
	float r = length(p);
	vec3 light = vec3(0.0);
	float cover = 0.0;
	if (kind > 9.5) {
		// A pointed shield with a raised rim. Split it along a jagged seam on break.
		float split = info.w < -.5 ? smoothstep(.16,.88,t) : 0.;
		vec2 h = p;
		h.y += split*.28;
		float seam = .075*sin(h.y*13.) + .045*sin(h.y*22.);
		float gap = abs(h.x-seam)-split*.38;
		h.x -= sign(h.x-seam)*split*.38;
		float x = abs(h.x);
		float edge = max(x-.54, max(h.y-.7+x*.36, .62*x+.97*x*x-h.y-.75));
		float fade = (1.-smoothstep(.46,1.,t))*(1.-smoothstep(.88,1.,r));
		float rim = exp(-abs(edge)*38.) + .42*exp(-abs(edge+.105)*65.);
		float crack = split*exp(-abs(gap)*26.);
		float inside = 1.-smoothstep(-.018,.018,edge);
		float crest = exp(-abs(x+abs(h.y-.05)*.65-.19)*34.);
		float sweep = exp(-abs(h.y+.42*h.x+1.-3.*t)*7.);
		float flare = info.w > .5 ? exp(-abs(r-.28-.94*t)*28.) : 0.;
		fade *= smoothstep(-.025,.0,gap+.026*(1.-split));
		cover = inside*.75*fade;
		light = (paint.rgb*(.25*inside+rim+exp(-abs(edge)*8.)*.55+flare)
			+ vec3(1.,.98,.88)*(.8*rim+inside*(crest+crack+sweep*.75)))*fade;
	} else if (kind > 8.5) {
		// A narrow white-hot edge surrounded by the weapon's colored plasma.
		float y = smoothstep(-1.,.55,p.y)*(1.-smoothstep(.56,1.,p.y));
		float line = abs(p.x)/max(.08,y);
		float core = exp(-line*8.)*y;
		float glow = exp(-line*2.7)*y;
		float fade = 1.-smoothstep(.32,1.,t);
		cover = glow*fade*.76;
		light = (paint.rgb*(glow*1.9+core) + vec3(1.,.94,.76)*core*2.5*(1.-t))*fade;
	} else if (kind > 7.5) {
		// A broken, spinning front that dissolves as the sparks overtake it.
		float angle = atan(p.y,p.x) + info.z*6.28 + t*1.6;
		float d = r - (.08+.79*(1.-pow(1.-t,3.)));
		float bands = .5+.5*sin(angle*5.+r*7.);
		float edge = exp(-abs(d)*41.) * (.14+bands*bands);
		float haze = exp(-abs(d)*8.) * .34;
		vec3 hue = paint.rgb;
		if (info.w > 5.5) {
			hue = mix(hue,vec3(.04,.44,1.),smoothstep(-.8,.8,cos(angle*3.)));
			edge += exp(-abs(d+.14)*64.)*(1.-bands)*.8;
		}
		light = hue*(edge+haze)*(1.-t*t)*(1.-smoothstep(.85,1.,r));
	} else if (kind > 6.5) {
		float flash = 1.-smoothstep(.05,.46,t);
		vec2 local = vec2(p.x,p.y-.50*flash);
		float halo = pow(max(0.,1.-length(local)),2.5);
		float cut = max(0.,1.-sqrt(abs(local.x))-sqrt(abs(local.y)));
		float trail = exp(-abs(p.x)*6.)*smoothstep(-1.,.45,p.y)*(1.-smoothstep(.45,1.,p.y));
		float glint = info.w >= 5. ? pow(max(0.,sin(t*12.+info.z*6.28)),4.) : 0.;
		// Hold the hue over sunlit terrain while keeping the outer glow additive.
		cover = min(.7, halo + .45*trail*flash)*(1.-smoothstep(.45,1.,t));
		light = (paint.rgb*(halo*1.45+trail*flash) + vec3(1.,.96,1.)*cut*(.64+glint*1.7))
			*(1.-smoothstep(.45,1.,t));
	} else if (kind < 0.5) {
		float body = max(0.0,1.0 - abs(p.x)) * smoothstep(-1.0,0.75,p.y) * (1.0 - smoothstep(0.75,1.0,p.y));
		light = mix(paint.rgb,vec3(1.0),body * 0.65) * body * (1.0 - t * t) * 1.7;
	} else if (kind < 1.5) {
		cover = (1.0 - smoothstep(0.55,0.95,r)) * (1.0 - smoothstep(0.7,1.0,t));
		light = paint.rgb * cover * (0.75 + 0.6 * smoothstep(0.5,0.0,length(p - vec2(0.25,0.3))));
	} else if (kind < 2.5) {
		float a = atan(p.y,p.x);
		float ray = pow(abs(cos(a * 3.0 + info.z * 6.0)),14.0) + 0.7 * pow(abs(cos(a * 2.0 - info.z * 9.0)),22.0);
		float core = exp(-r * 6.5) * 2.2;
		float star = ray * max(0.0,1.0 - r) * 1.3 * exp(-r * 1.4);
		float ring = exp(-abs(r - 0.15 - 0.7 * t) * 24.0) * 0.5;
		float fade = pow(1.0 - t,1.5);
		light = mix(paint.rgb,vec3(1.0),clamp(core * 0.8,0.0,0.85)) * (core + star + ring) * fade * step(r,1.0);
	} else if (kind < 3.5) {
		// A crescent wiped along its length: thick middle, needle ends.
		float u = p.y;
		float bend = 0.34 * (1.0 - u * u) - 0.2;
		float width = 0.15 * (1.0 - u * u) * (1.0 - t * 0.75) + 0.001;
		float d = (p.x - bend) / width;
		float wipe = smoothstep(-1.1,-0.7,u - (t * 2.4 - 1.7));
		float body = exp(-d * d * (d > 0.0 ? 2.6 : 0.7)) * (1.0 - smoothstep(0.86,1.0,abs(u))) * wipe;
		light = mix(paint.rgb,vec3(1.0),exp(-d * d * 4.0) * 0.9) * body * 1.9 * (1.0 - smoothstep(0.55,1.0,t));
	} else {
		float a = atan(p.x,p.y);
		float shape;
		if (kind < 4.5) {
			// Gouge cut along the blow.
			float bend = 0.16 * (1.0 - p.y * p.y) - 0.08;
			float width = 0.11 * (1.0 - p.y * p.y);
			shape = 1.0 - smoothstep(width * 0.55,width + 0.012,abs(p.x - bend));
			shape *= step(abs(p.y),0.98);
		} else {
			// Cracks for blunt hits, a soft scorch for spells.
			float jag = abs(fract(a * 7.0 / 6.2832 + 0.09 * sin(r * 13.0 + info.z * 30.0) + info.z) - 0.5) * r;
			float crack = (1.0 - smoothstep(0.012,0.05 * (1.15 - r),jag)) * (1.0 - smoothstep(0.55,0.95,r));
			float scorch = smoothstep(0.92,0.1,r + 0.09 * sin(a * 9.0 + info.z * 40.0)) * 0.85;
			shape = kind < 5.5 ? max(crack,scorch * 0.35) : scorch;
		}
		float hot = pow(max(0.0,1.0 - t * 3.2),1.6);
		cover = shape * 0.62 * (1.0 - smoothstep(0.45,1.0,t));
		light = vec3(0.035,0.024,0.02) * cover + paint.rgb * shape * hot * 1.35;
	}
	ALBEDO = light;
	ALPHA = clamp(cover,0.0,1.0);
}
