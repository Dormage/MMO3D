shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, shadows_disabled;

// A low-contrast engraved rosette between the two inner stone rings.
// Keep it fainter than the opaque runes and the raid's damage indicators.
float stroke(float d, float aa) {
	return 1.0-smoothstep(0.0,aa,abs(d));
}
void fragment() {
	vec2 p = (UV-.5)*29.0;
	float r = length(p);
	float a = atan(p.y,p.x+.0001);
	float aa = max(.06, fwidth(r)*1.25);
	float sector = mod(a+PI/12.0,PI/6.0)-PI/12.0;
	vec2 leaf = r*vec2(cos(sector),abs(sin(sector)));
	float petals = stroke(length(leaf-vec2(9.4,5.5))-6.75,aa);
	float inset = stroke(length(leaf-vec2(9.4,5.5))-6.5,aa);
	float star = abs(leaf.x-11.3)+leaf.y*2.7;
	float gem = stroke(star-1.6,aa)+.5*stroke(star-.84,aa);
	float frame = stroke(r-5.73,aa)+stroke(r-13.92,aa);
	float pulse = pow(max(0.0,cos(2.0*a-r*.4-TIME*.42)),8.0);
	float gate = smoothstep(5.45,5.65,r)*(1.0-smoothstep(13.9,14.18,r));
	ALBEDO = mix(vec3(.25,.36,.95),vec3(.62,.27,.87),.5+.5*sin(a*6.0));
	ALPHA = gate*(.19+.23*pulse)*(.72*petals+.4*inset+frame+gem);
}
