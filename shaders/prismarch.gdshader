shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
uniform float phase;
uniform float strand = 0.0;

void vertex() {
	if (strand != 0.0) {
		float a = phase * 9.0 - UV.x * 4.7 + strand * 1.57;
		float r = 1.45 + 1.28 * smoothstep(.1,.45,phase);
		VERTEX = vec3(cos(a)*r, 1.84 + strand*sin(a+.7)*.98 + (UV.y-.5)*.29, sin(a)*r);
	}
}

float stroke(float d) {
	return .86 * exp(-abs(d)*310.0) + .28 * exp(-abs(d)*65.0);
}

void fragment() {
	vec3 cyan = vec3(.09,.8,1.);
	vec3 magenta = vec3(1.,.04,.74);
	vec3 gold = vec3(1.,.57,.09);
	float fade = smoothstep(.01,.32,phase)*(1.-smoothstep(.72,1.,phase));
	if (strand != 0.0) {
		float d = abs(UV.y-.5);
		ALBEDO = (strand>0.0 ? cyan : magenta) * (exp(-d*7.) + 1.35*exp(-d*38.));
		ALPHA = fade * smoothstep(.0,.85,UV.x) * (1.-smoothstep(.94,1.,UV.x));
	} else {
		vec2 p = (UV-.5)*2.;
		float r = length(p);
		float a = atan(p.y,p.x)+phase*1.6;
		float sector = 6.283185/12.;
		vec2 q = vec2(cos(mod(a,sector)-sector*.5), sin(mod(a,sector)-sector*.5))*r;
		float rune = abs(q.x-.685)+abs(q.y)*1.45-.106;
		float rays = pow(max(0.,cos(60.*a)),8.) * smoothstep(.63,.78,r);
		float pulse = smoothstep(.47,.81,phase);
		vec3 rings = gold * (stroke(rune) + stroke(r-.68)*.53 + stroke(r-.77)*(1.+rays));
		rings += mix(magenta,cyan,pulse) * (stroke(r-.57)+stroke(r-.81)+1.8*stroke(r-pulse));
		ALBEDO = rings + .13*cyan*exp(-abs(r-.67)*8.);
		ALPHA = fade * (1.-smoothstep(.92,1.,r));
	}
}
