shader_type spatial;
render_mode unshaded, blend_premul_alpha, cull_disabled, depth_draw_never, shadows_disabled;
// Sand spiralling down a funnel into the open mouth. UV.y runs from the throat
// to the rim. Premultiplied so gold stays gold in front of bright dunes.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float power;
uniform float spin;
uniform float reach = 1.0;

void vertex() {
	float y = UV.y;
	float a = UV.x*6.283185;
	float wide = mix(.34,1.5,pow(y,1.25))*(1.0+.05*sin(a*3.0+spin*2.0+y*5.0));
	VERTEX = vec3(cos(a)*wide,sin(a)*wide,y*1.9*reach);
}

float band(float x, float w) {
	x = abs(fract(x)-.5)*2.0;
	return smoothstep(1.0-w,1.0,x);
}

void fragment() {
	float y = UV.y;
	// Bands wind tighter near the throat.
	float coil = UV.x*3.0+1.7*sqrt(y)+spin;
	float broad = band(coil,.62);
	float fine = band(coil*2.0+.35,.22);
	float hot = band(coil+.1,.16);
	float body = smoothstep(0.0,.08,y)*(1.0-smoothstep(.55,1.0,y));
	float cover = power*body*clamp(.16+.6*broad+.6*fine,0.0,.92);
	vec3 sand = mix(tone*vec3(.55,.42,.3),edge,clamp(.18*broad+.75*fine,0.0,1.0));
	ALBEDO = sand*cover+(edge*1.3+vec3(.1))*hot*body*power*(1.0-.7*y);
	ALPHA = min(1.0,cover+.4*hot*body*power);
}
