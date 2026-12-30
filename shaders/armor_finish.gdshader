shader_type spatial;
render_mode cull_disabled;
#include "res://shaders/armor_light.gdshaderinc"
uniform float polish;
uniform bool brocade;
uniform vec4 thread : source_color;
varying vec3 local;
void vertex() { local = VERTEX; }
void fragment() {
	// Both faces of a fold must light correctly, including mirrored sleeves.
	vec3 n = dot(NORMAL,VIEW) < 0. ? -NORMAL : NORMAL;
	NORMAL = n;
	vec3 dye = mix(COLOR.rgb,COLOR.rgb*COLOR.rgb,.65);
	float detail = 1.0-smoothstep(.002,.016,length(fwidth(local)));
	vec2 xy = (local.xy+local.z*vec2(.55,.28))*450.;
	float fleck = fract(52.982*fract(dot(floor(xy),vec2(.06711,.005837))));
	dye *= 1.+detail*(fleck-.5)*.24;
	// Embossed lozenges fade to the base dye as the camera pulls back.
	if (brocade && UV.x < .5) {
		vec2 repeat_uv = vec2(local.x+.57*local.z,local.y)*vec2(17.,12.);
		vec2 cell = abs(fract(repeat_uv)-.5);
		float stitch = 1.-smoothstep(.025,.088,abs(cell.x+cell.y-.35));
		dye = mix(dye,thread.rgb,detail*stitch*.32*polish);
	}
	ROUGHNESS = .83;
	if (UV.x>.5) {
		vec3 r = reflect(-VIEW,n);
		float light = .5+.5*cos(r.y*8.+r.x*4.+local.y*11.);
		dye *= .74+.36*light;
		METALLIC = .23+.22*polish;
		ROUGHNESS = .49-.25*polish;
		dye *= 1.08+.38*polish*pow(light,6.);
		if (UV.x>1.5) {
			ROUGHNESS = .12;
		}
	}
	// Keep silver panels below the inlay highlights in bright town light.
	// Preserve the gold edging and the colours of the actual light sources.
	if (tier >= 5. && UV.y < .5) {
		float silver = smoothstep(.49,.78,min(COLOR.r,min(COLOR.g,COLOR.b)));
		dye *= mix(vec3(1.),vec3(.62,.69,.79),silver);
	}
	// Only the faces authored as stones, inlay or signature details emit.
	if (lit && tier >= 3. && UV.y > .5) {
		float wave = pulse(UV2.x);
		float strength = tier==3. ? .19 : (tier==4. ? .39 : (tier==5. ? .66 : 1.));
		if (UV.y<1.5) {
			// A bright stone stays legible between travelling highlights.
			dye *= .42;
			EMISSION = enamel(wave)*strength*(.94+.56*wave);
		} else {
			bool special = UV.y>2.5;
			float energy = strength*(special ? .74+wave : .38+.74*wave);
			dye *= 1.-min(.87,energy);
			EMISSION = enamel(wave)*energy;
		}
	}
	ALBEDO = dye;
}
