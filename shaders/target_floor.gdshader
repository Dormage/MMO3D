shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform vec4 tint : source_color;
uniform bool fighting;
uniform bool selected;
// The hostile target: a thick band with arrows turning around it.
uniform bool marked;
// Everyone else steps back while there is a marked target.
uniform float fade = 1.0;
// 1 when the target was just picked, 0 once it has settled.
uniform float pop = 0.0;

float ring(float r, float middle, float half_width, float aa) {
	return 1.0-smoothstep(half_width,half_width+aa,abs(r-middle));
}

void fragment() {
	vec2 p = (UV-vec2(0.5))*2.0;
	float r = length(p);
	float aa = max(fwidth(r),0.002);
	if (marked) {
		// Four arrows outside the band, pointing at the body.
		float turn = atan(p.y,p.x)+TIME*0.9;
		float quarter = PI*0.5;
		float side = (mod(turn,quarter)-quarter*0.5)*r;
		float along = clamp((r-0.76)/0.2,0.0,1.0);
		float inside = step(0.76,r)*step(r,0.96);
		float arrow = inside*(1.0-smoothstep(0.17*along,0.17*along+aa,abs(side)));
		float dark_arrow = step(0.72,r)*step(r,1.0)*(1.0-smoothstep(0.045+0.17*along,0.045+0.17*along+aa,abs(side)));
		float band = ring(r,0.67,0.045,aa);
		float light = max(band,arrow);
		float dark = max(ring(r,0.67,0.085,aa),dark_arrow)*0.75;
		float fill = r<0.67 ? 0.16+0.35*pop : 0.0;
		ALBEDO = mix(vec3(0.05,0.025,0.01),mix(tint.rgb,vec3(1.0),pop*0.7),max(light,step(dark,0.01)));
		ALPHA = max(max(light,dark),fill);
	} else {
		float rim = ring(r,0.94,0.012,aa);
		ALBEDO = tint.rgb;
		ALPHA = max(rim*(selected ? 0.94 : 0.52), fighting && r<0.94 ? 0.14 : 0.0)*fade;
	}
}
