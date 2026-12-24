shader_type spatial;
render_mode cull_disabled;
uniform sampler2D atlas : source_color;
uniform vec3 tone : source_color;
uniform int face;
void fragment() {
	vec3 base = texture(atlas,UV).rgb;
	vec3 reference = OUTPUT_IS_SRGB ? vec3(.898,.631,.506) : vec3(.784,.356,.22);
	vec3 skin = base * tone / reference;
	// The face occupies the left half of the atlas, with the nose pointing right.
	vec2 p = vec2(UV.x-.18,abs(UV.y-.588));
	float cheek = 1.-smoothstep(.015,.102,length(p-vec2(.042,.18)));
	if (face==1 || face==2) skin = mix(skin,skin*vec3(1.09,.54,.53),cheek*.57);
	if (face==2) {
		vec2 cell = floor(p*56.);
		vec2 offset = .25+.5*fract(sin(vec2(dot(cell,vec2(17.,31.)),dot(cell,vec2(47.,13.))))*483.2);
		float spots = 1.-smoothstep(.10,.24,distance(fract(p*56.),offset));
		skin *= 1.-.78*spots*cheek;
	}
	if (face==3) {
		float mark = abs(p.x-.044-.43*(p.y-.18));
		float stripe = 1.-smoothstep(.005,.009,min(mark,abs(mark-.024)));
		float edge = smoothstep(.124,.15,p.y)*(1.-smoothstep(.24,.26,p.y));
		skin = mix(skin,vec3(.025,.102,.164),stripe*edge*.93);
	}
	ALBEDO = skin;
	ROUGHNESS = .65;
	SPECULAR = .26;
#ifdef STEALTH
	ALPHA = 0.36;
#endif
}
