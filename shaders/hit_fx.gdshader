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
	if (kind < 0.5) {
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
