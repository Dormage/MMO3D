shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, shadows_disabled;
#include "res://shaders/armor_light.gdshaderinc"
uniform vec4 tint : source_color;
varying vec3 point;

void vertex() {
	point = VERTEX;
}

void fragment() {
	// Restrict the imported helmet to the original clasp and, at the top
	// two tiers, an engraved motif across the crown visible from above.
	vec3 pin = family < 2 ? vec3(0.,-.106,.301) : vec3(0.,.242,.266);
	float gem = 1.-smoothstep(.012,.053,length(point-pin));
	vec2 p = vec2(abs(point.x),point.z);
	float mark = 0.;
	float setting = 0.;
	float aa = max(.002,length(fwidth(p))*.48);
	if (tier >= 5. && point.y > .29) {
		float d;
		if (family == 0) {
			// Compass rose inside the orbit of the circlet.
			d = min(abs(length(p)-.149),abs(p.x+.62*abs(p.y)-.10));
			if (tier >= 6.) d = min(d,abs(p.x*1.7+abs(p.y)-.096));
		} else if (family == 1) {
			// Feather veins taper into the hood seam.
			float u = p.y+.13;
			d = abs(p.x-.55*u);
			if (tier >= 6.) d = min(d,min(abs(p.x-.55*u-.054),abs(p.x-.55*u+.054)));
			d = max(d,length(p)-.188);
		} else if (family == 2) {
			// Separate links on either side of the centre ridge.
			vec2 cell = vec2(p.x-.128,mod(p.y+.04,.08)-.04);
			d = abs(length(cell*vec2(1.,.72))-.033);
			if (tier >= 6.) d = min(d,abs(p.x-.06-.36*abs(p.y)));
			d = max(d,length(p)-.188);
		} else {
			// Vents cut into the dome parallel to the visor.
			d = abs(p.y-.05-.64*p.x);
			if (tier >= 6.) d = min(d,min(abs(p.y+.04-.64*p.x),abs(p.y+.132-.64*p.x)));
			d = max(d,max(.045-p.x,length(p)-.203));
		}
		mark = (1.-smoothstep(.004,.008+aa,d))*min(1.,.012/aa);
		// Silver cloth and mail can reach white in sunlight. Inset the
		// luminous line into dark enamel to keep its shape legible.
		if (tier >= 6. && (family == 0 || family == 2)) {
			setting = (1.-smoothstep(.011,.015+aa,d))*min(1.,.017/aa);
		}
	}
	float coverage = max(setting,mark);
	if (!lit || (gem <= 0. && coverage <= 0.)) discard;
	float wave = pulse(p.y*18.+p.x*8.);
	if (coverage > 0.) {
		vec3 line = enamel(wave)*(tier==6. ? 1.+.54*wave : .76+.42*wave);
		ALBEDO = mix(vec3(.035,.075,.16),line,mark/coverage);
		ALPHA = coverage*(tier==6. ? .95 : .35+.35*wave);
	} else {
		ALBEDO = tint.rgb*1.35;
		ALPHA = gem*(.06+.048*tier);
	}
}
