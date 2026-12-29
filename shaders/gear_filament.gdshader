shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;

// A tapered light blade and up to two helices in one instanced draw.
// The centerline lives in the weapon's space, only the width faces the camera.
#include "res://shaders/glow_coverage.gdshaderinc"
uniform vec4 tint : source_color;
uniform float tier;
uniform float start;
uniform float tip;
uniform float extension;
uniform float rear_tip;
uniform float rear_extension;
uniform float curve;
uniform float steel_curve;
uniform float arc_length = 0.0;
uniform float arc_fraction = 0.0;
uniform bool bow;
varying float strand;
varying float pulse;

// Both halves run from the hand outward. Keep the existing forward
// curvature and pulse speed independent of the pommel's length.
float phase(float v) {
	return bow ? v : (v < 0.25 ? 1.0 - 4.0*v : (v - 0.25)/0.75);
}

float light_fraction(bool rear) {
	if (rear) return rear_extension/(start-rear_tip);
	return arc_fraction > 0.0 ? arc_fraction : extension/(tip-start);
}

vec3 shaft(float t, bool rear) {
	float y = mix(start, rear ? rear_tip : tip, t);
	float z = curve*t*t;
	if (rear) {
		z = 0.;
	} else if (tier >= 4.) {
		// Track the steel all the way to its tip, then continue outwards.
		float length_steel = tip - extension;
		float u = min(1., (y-start)/(length_steel-start));
		z = steel_curve*u*u + (curve-steel_curve)*max(0.,(y-length_steel)/extension);
	}
	return vec3(0., y, z);
}

vec3 path(float t, float id, bool rear, vec3 center, vec3 axis, float step_t) {
	t += step_t;
	vec3 p;
	vec3 across = vec3(0.,0.,1.);
	if (!rear && arc_fraction > 0.) {
		// The baked strip stores its local tangent in NORMAL. Project the
		// neighboring samples along that tangent for the camera-facing width.
		p = center + axis * step_t * arc_length;
		across = vec3(0.,-axis.z,axis.y);
	} else {
		p = shaft(t, rear);
	}
	if (id > 0.5) {
		float angle = t * (bow ? 15.0 : (rear ? 6.4 : 9.8)) - TIME * (2.7 + tier * 0.33) + id * PI;
		float radius = (0.12 + (tier - 4.0)*0.052) * sin(t*PI);
		if (bow) radius = (0.085 + (tier - 4.0)*0.024) * sin(abs(2.0*t-1.0)*PI);
		if (rear) radius *= .65;
		p += radius * (vec3(cos(angle),0.,0.) + across*sin(angle));
	}
	return p;
}

void vertex() {
	strand = float(INSTANCE_ID);
	pulse = tier >= 5.0 ? 0.5 + 0.5*sin(TIME*4.8) : 0.28;
	bool rear = !bow && UV.y < .25;
	float t = phase(UV.y);
	vec3 p = path(t,strand,rear,VERTEX,NORMAL,0.);
	vec3 tangent = path(t,strand,rear,VERTEX,NORMAL,0.006)
			- path(t,strand,rear,VERTEX,NORMAL,-0.006);
	if (rear) tangent = -tangent;
	vec2 dir = (MODELVIEW_MATRIX * vec4(tangent,0.)).xy;
	vec2 side = normalize(vec2(-dir.y,dir.x)+vec2(0.000001,0.0));
	float width = strand < 0.5 ? (0.038 + tier*0.026) : (strand < 1.5 ? 0.061 : 0.042);
	if (rear) width *= .76;
	float swell = smoothstep(0.0,0.22,t) * (1.0-smoothstep(0.73,1.0,t));
	float reach = bow ? abs(2.0*t-1.0) : t;
	if (strand < 0.5 && tier >= 4.) {
		// Broad at the transition, then taper to a sharp luminous point.
		float steel_end = 1.-light_fraction(rear);
		width *= bow ? 1.1 : 1.42;
		swell = smoothstep(0.,steel_end,reach) * (1.-pow(max(0.,(reach-steel_end)/(1.-steel_end)),1.6));
	}
	vec4 view = MODELVIEW_MATRIX * vec4(p,1.);
	view.xy += side * (UV.x*2.-1.) * width * (0.15+swell*0.85) * (1.+0.26*pulse) * length(MODEL_MATRIX[1].xyz);
	POSITION = PROJECTION_MATRIX * view;
}

void fragment() {
	bool rear = !bow && UV.y < .25;
	float t = phase(UV.y);
	float x = abs(UV.x*2.0-1.0);
	float soft = pow(1.0-x,2.4);
	float core = 1.0-smoothstep(0.025,0.15,x);
	float flash = pow(max(0.,cos(9.*t-TIME*5.)),6.);
	float reach = bow ? abs(2.0*t-1.0) : t;
	float envelope = smoothstep(0.,0.12,reach)*(1.0-smoothstep(0.92,1.,reach));
	vec3 hue = tint.rgb;
	if (strand < 0.5) {
		float fraction = light_fraction(rear);
		float beyond = smoothstep(1.-fraction-0.055,1.-fraction,reach);
		ALBEDO = hue * soft + mix(hue,vec3(1.),0.48) * core * (0.17+0.85*beyond+0.38*flash);
		ALPHA = envelope * (0.21 + 0.10*tier + 0.36*pulse);
		if (tier >= 4.) {
			float d = (reach-1.)/fraction + 1.;
			float blade = smoothstep(-0.2,0.08,d);
			float ridge = 1.-smoothstep(0.11,0.28,x);
			float seam = exp(-abs(d)*13.);
			vec3 edge = tier >= 6. ? mix(vec3(0.36,0.13,1.),vec3(0.06,0.91,1.),smoothstep(0.12,0.87,d)) : hue;
			vec3 aura = mix(hue,edge,smoothstep(0.,0.74,d));
			vec3 crystal = mix(aura,vec3(1.),0.56+0.32*flash)*ridge;
			ALBEDO = mix(ALBEDO, crystal + aura*soft*1.35 + edge*core*0.52, blade) + hue*soft*seam;
			ALPHA = smoothstep(0.,0.10,reach)*(1.-smoothstep(0.968,1.,reach))*(0.66+0.32*pulse+0.22*blade);
		}
	} else {
		if (tier >= 6.) {
			hue = strand < 1.5 ? mix(vec3(0.03,0.42,1.),vec3(0.51,0.045,1.),0.5+0.5*sin(6.*t-TIME*3.)) : tint.rgb;
		}
		ALBEDO = hue * (1.24*soft+0.57*core) + vec3(0.41+0.65*flash)*core;
		ALPHA = envelope * (0.65 + 0.35*pulse + 0.4*flash);
	}
	vec3 light_out = ALBEDO;
	float alpha_out = ALPHA;
	cover(light_out,alpha_out);
	ALBEDO = light_out;
	ALPHA = alpha_out;
}
