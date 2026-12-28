shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
// Eight ribbons thrown from the tentacle tips. Each follows its own arc and
// all of them meet at the goal on the contact tick.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform vec3 starts[8];
uniform vec3 pulls[8];
uniform vec3 goal;
uniform float flight;
uniform float cool;
varying float heat;

vec3 arc(int i, float f) {
	vec3 a = mix(starts[i],pulls[i],f);
	vec3 bend = pulls[i]*.35+goal*.65+vec3(0.0,.55,0.0);
	vec3 b = mix(pulls[i],bend,f);
	vec3 c = mix(bend,goal,f);
	return mix(mix(a,b,f),mix(b,c,f),f);
}

void vertex() {
	int i = INSTANCE_ID;
	float u = UV.x;
	// Later comets leave later and catch up.
	float f = clamp((flight-.028*float(i))/(1.0-.028*float(i)),0.0,1.0);
	float eased = f*f*(1.6-.6*f);
	float tail = min(eased,.44+.10*sin(float(i)*2.4))*(1.0-cool);
	float s = eased-tail*(1.0-u);
	vec3 p = arc(i,s);
	vec3 along = arc(i,min(1.0,s+.02))-arc(i,max(0.0,s-.02));
	vec3 eye = (inverse(MODEL_MATRIX)*vec4(CAMERA_POSITION_WORLD,1.0)).xyz;
	vec3 side = normalize(cross(along+vec3(.0001),eye-p));
	float width = .085*pow(u,.7)*(1.0-smoothstep(.93,1.0,u)*.6);
	VERTEX = p+side*(UV.y*2.0-1.0)*width;
	heat = smoothstep(0.0,.06,f)*(1.0-cool);
	COLOR = vec4(mod(float(i),2.0));
}

void fragment() {
	float core = 1.0-abs(UV.y*2.0-1.0);
	vec3 hue = mix(tone,mix(tone,edge,.55),COLOR.r);
	ALBEDO = hue*1.5*core+edge*2.0*pow(core,4.0)*UV.x;
	ALPHA = heat*pow(core,1.3)*pow(UV.x,1.4);
}
