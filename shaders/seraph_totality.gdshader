shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
uniform bool sun;
uniform bool crown;
uniform bool eclipse;
uniform float ring = .635;
uniform float charge;
uniform float age = -1.;

void vertex(){
	if(sun){
		MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0]*length(MODEL_MATRIX[0].xyz),
			INV_VIEW_MATRIX[1]*length(MODEL_MATRIX[1].xyz),INV_VIEW_MATRIX[2],MODEL_MATRIX[3]);
	}
}

float ink(float d,float width){
	return 1.-smoothstep(width,width+max(.001,fwidth(d)),abs(d));
}

void fragment(){
	vec2 p = UV*2.-1.;
	float d = length(p);
	float a = atan(p.y,p.x+.00001);
	vec3 gold = eclipse ? vec3(1.6,.096,.24) : vec3(1.56,.66,.07);
	vec3 night = eclipse ? vec3(.98,.16,1.8) : vec3(.41,.14,1.46);
	vec3 tint = mix(night,gold,smoothstep(-.2,.2,p.x+.11*sin(4.*a+charge*6.)));
	float t = max(0.,age);
	if(sun){
		// The occluding disk crosses the sun and leaves one last point of light.
		float occult = smoothstep(.16,.78,charge);
		float moon = length(p+vec2(.48,-.14)*(1.-occult))-.524;
		float rays = .57+.23*sin(19.*a+charge*8.-d*10.)+.17*sin(33.*a-charge*12.);
		float fire = exp(-abs(d-.54)*(13.-8.*rays));
		float edge = exp(-abs(d-.54)*91.);
		vec2 q = p-.54*vec2(cos(charge*5.),sin(charge*5.));
		float flash = exp(-length(q)*13.)+exp(-abs(q.y)*100.-abs(q.x)*5.);
		float face = (1.-smoothstep(.48,.55,d))*smoothstep(-.028,.002,moon);
		ALBEDO = vec3(.026,.005,.056)+tint*(fire+.46*edge)+vec3(1.9,1.48,.93)*(edge+face+flash);
		ALPHA = (1.-smoothstep(.84,1.,d))*min(1.,1.-smoothstep(.54,.56,d)+fire+flash)
			*(1.-smoothstep(.0,.2,t));
	}else{
		// The twelve points settle at the feet of the swords before release.
		float spin = crown ? (1.-smoothstep(.04,.54,charge))*1.04 : -.75*charge;
		float n = crown ? 12. : 6.;
		float sector = TAU/n;
		float phi = mod(a-spin,sector)-.5*sector;
		vec2 q = d*vec2(cos(phi),sin(phi));
		float lozenge = abs(q.x-ring)+1.62*abs(q.y);
		float crest = ink(lozenge-.117,.006)+.54*ink(lozenge-.066,.004);
		float petal = ink(length(q-vec2(.391,.19))-.409,.004)*smoothstep(.08,.38,d);
		float runes = ink(sin((a-spin)*54.),.17)*ink(d-.936,.013);
		float rim = ink(d-.986,.009)+.45*ink(d-.899,.004);
		float fill = smoothstep(.0,.06,charge)*(1.-smoothstep(.95,.984,d));
		float warn = exp(-abs(d-.974)*22.)*(.25+.65*charge);
		float wave = exp(-abs(d-2.7*t)*24.);
		// Per-sector split rays erupt from the outer crown on the hit tick.
		float fissure = abs(q.y+.021*sin(q.x*51.+phi*3.)+.029*cos(q.x*15.));
		float cracks = exp(-fissure*79.)*smoothstep(.08,.51,d)+.64*exp(-lozenge*10.);
		float pulse = (age<0.?0.:1.)*(wave*.8+exp(-t*8.)*.29+cracks*1.48);
		float art = crest+.49*petal+.55*runes+rim;
		ALBEDO = vec3(.029,.006,.071)+tint*(warn+art*.86+pulse)+vec3(.91,.83,.66)*(.46*rim+pulse*.69);
		ALPHA = clamp(fill*(.35+.24*charge)+art+warn+pulse,0.,1.)*(1.-smoothstep(.991,1.,d))*(1.-smoothstep(.21,.661,t));
	}
}
