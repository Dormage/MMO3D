shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform float charge;
uniform float age = -1.;
uniform bool nova;

void vertex() {
	// Cover sub-tile variations between samples on the sand.
	vec3 p = (MODELVIEW_MATRIX*vec4(VERTEX,1.)).xyz;
	POSITION = PROJECTION_MATRIX*vec4(p*(1.-.115/max(length(p),.2)),1.);
}

void fragment() {
	vec2 x = UV*2.-1.;
	float d = length(x);
	if (d>1.) discard;
	float a = atan(x.y,x.x+.00001);
	float t = max(age,0.);
	float glow = smoothstep(.06,.92,charge);
	float sand = sin(6.*a+28.*d-charge*11.-t*9.)*.33+.67;
	float wave = age<0.?0.:1.-smoothstep(.0,.13,abs(d-t*3.71));
	float rim = 1.-smoothstep(.005,.017,abs(d-.979));
	float stroke = abs(fract(a*12./TAU+.5)-.5);
	float facets = abs(d-.823)+stroke*.493;
	float scarab = 1.-smoothstep(.006,.019,abs(facets-.121));
	float mark = 1.-smoothstep(.003,.012,abs(d-.691));
	float rays = 1.-smoothstep(.005,.021,abs(d-.728+stroke*.855));
	float sun = 1.-smoothstep(.016,.039,abs(d-.304));
	float split = abs(stroke-.24+.063*sin(d*42.+a*4.)+.024*sin(d*127.));
	float cracks = (1.-smoothstep(.0,.038,split))*smoothstep(.24,.56,d);
	float sparks = step(.885,d)*step(d,.935)*(1.-smoothstep(.022,.056,abs(fract(a*60./TAU+.5)-.5)));
	float gold = rim+sparks*.79+(sun+rays*.84+mark*.59)*glow + cracks*glow*glow*.42;
	float turquoise = scarab + .36*(1.-smoothstep(.013,.05,facets));
	vec3 c = mix(vec3(.029,.012,.046),vec3(.39,.052,.025),sand*glow*smoothstep(.285,.352,d));
	c += vec3(1.,.51,.062)*gold + vec3(.05,.81,.94)*turquoise;
	c += (vec3(1.7,.67,.085)+cracks)*wave;
	if (!nova) c += vec3(.94,.19,.012)*(1.-smoothstep(.01,.26,d))*glow;
	ALBEDO = c;
	ALPHA = clamp(.16+.48*glow+gold+turquoise+wave,0.,1.)*(1.-smoothstep(.984,1.,d))*(1.-smoothstep(.25,.645,t));
}
