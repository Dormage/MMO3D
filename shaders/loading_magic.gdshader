shader_type canvas_item;
render_mode unshaded;

uniform vec2 bar_size = vec2(1200.,56.);
uniform float fill : hint_range(0.,1.);

float band(float d, float width) {
	return 1.0 - smoothstep(width - .6, width + .6, d);
}

void fragment() {
	vec2 p = (UV - .5) * bar_size;
	float half_span = max(1., bar_size.x * .5 - 17.);
	float x = p.x + half_span;
	float y = abs(p.y);
	float edge = max(y, abs(p.x) - half_span + y);
	float rim = band(edge, 10.);
	float inside = band(edge, 7.);
	vec3 gold = mix(vec3(.48,.25,.13), vec3(1.,.86,.55), band(edge,9.));
	vec3 col = mix(gold, vec3(.047,.031,.13), inside);
	float tip = x - 2. * half_span * fill;
	float lit = step(.00001,fill);
	float front = lit * (1.-smoothstep(-.8,.8,tip));
	float wave = sin(.029*x - TIME*2.7 + .7*sin(.06*x + TIME));
	float ribbon = abs(p.y - wave*3.);
	vec3 mana = mix(vec3(.49,.12,1.),vec3(.06,.68,1.),.5+.5*sin(UV.x*10.-TIME*1.6));
	vec3 core = mana + vec3(.32,.44,.55)*exp(-ribbon*.68) + .24*band(y,2.);
	col = mix(col, core, inside*front);
	float flare = lit * exp(-abs(tip)*.08);
	col += inside * flare * vec3(.85,.95,1.);
	float aura = exp(-.19*max(0.,y-9.)) * (.43*front+.6*flare);
	// Taper the light before the edges of the quad, including at full progress.
	aura *= 1. - smoothstep(0., 16., abs(p.x) - half_span);
	aura *= 1. - smoothstep(15., bar_size.y * .5, y);
	col = mix(mana, col, rim);
	float alpha = max(rim, aura);
	// Faceted amethyst end caps with gold bezels.
	float dx = abs(p.x)-half_span;
	float gem = abs(dx)+y*.78;
	col = mix(col, gold, band(gem,13.));
	col = mix(col, vec3(.43,.16,.85)+.32*step(0.,dx)-.18*sign(p.y),band(gem,10.));
	col += vec3(.7,.82,1.)*band(gem,3.);
	COLOR = vec4(col,max(alpha,band(gem,13.)));
}
