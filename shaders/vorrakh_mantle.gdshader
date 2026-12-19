shader_type spatial;
render_mode cull_disabled, diffuse_lambert;

uniform int layer;
uniform vec2 pulse;
varying vec3 rock;

void vertex() {
	rock = VERTEX;
}

void fragment() {
	if (!FRONT_FACING) NORMAL = -NORMAL;
	float rim = 1.-clamp(dot(NORMAL,VIEW),0.,1.);
	float facet = dot(rock,vec3(.46,1.15,.42));
	float sweep = abs(rock.y+.29*abs(rock.x)-pulse.x*10.);
	float heat = pulse.y*(.52+1.23*(1.-smoothstep(.0,1.23,sweep)));
	float glint = pow(max(0.,cos(facet*1.6-TIME*1.32)),20.);
	vec3 pigment = COLOR.rgb;
	vec3 fire = vec3(1.,.165,.019);
	ALBEDO = pigment;
	if (layer==0) {
		// Cool volcanic glass with a hot bounce under the lip of each plate.
		METALLIC = .22;
		ROUGHNESS = .47;
		vec3 rock_light = vec3(.177,.133,.216)*(.69+rim*rim);
		EMISSION = sqrt(pigment)*.49+rock_light + fire*(.063+.36*heat)*(.27+rim);
	} else if (layer==1) {
		ROUGHNESS = .43;
		EMISSION = pigment*(.45+.22*rim+.25*glint)+fire*heat*.33;
	} else if (layer==2) {
		ROUGHNESS = .29;
		METALLIC = .58;
		EMISSION = pigment*(.65+.54*rim)+vec3(1.,.56,.19)*(.32*glint+.57*heat);
	} else if (layer==3) {
		// The dark throat, glowing faults and yellow-hot pupils share a surface.
		float flow = .15*sin(facet*5.-TIME*3.)+.08*sin(rock.y*7.+TIME*2.);
		ROUGHNESS = 1.;
		SPECULAR = 0.;
		ALBEDO = vec3(0.);
		EMISSION = pigment*vec3(1.9,1.49,.65)*(.91+flow+.68*heat)
			+ vec3(1.,.41,.03)*pigment.g*(.49+heat)+pigment.g*vec3(.09,.17,.1);
	} else {
		ROUGHNESS = .94;
		SPECULAR = .12;
		EMISSION = sqrt(pigment)*(.72+.51*rim+.46*heat);
	}
}
