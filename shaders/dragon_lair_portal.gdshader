shader_type spatial;
// Unshaded, self-lit vortex for the Black Dragon Lair's arrival portal. The
// mesh's UVs are a square projection of the disc, so rotating UV around the
// centre keeps every sample inside the texture and spins the swirl.
render_mode unshaded, cull_disabled;

uniform sampler2D portal_texture : source_color, filter_linear_mipmap, repeat_disable;
uniform vec3 tint : source_color = vec3(0.70, 0.58, 1.0);
uniform float spin_speed = 0.20;
uniform float energy = 1.80;

void fragment() {
	vec2 p = UV - vec2(0.5);
	float radius = length(p);
	float angle = TIME * spin_speed * 3. + radius * 2.4;
	float cs = cos(angle);
	float sn = sin(angle);
	p = mat2(vec2(cs, -sn), vec2(sn, cs)) * p;
	vec3 c = texture(portal_texture, p + vec2(0.5)).rgb;
	float pulse = 0.90 + 0.10 * sin(TIME * 1.35 + radius * 5.0);
	float r = 2.*radius;
	float theta = atan(p.y,p.x+.00001);
	float ring = exp(-48.*abs(r-.89));
	float arc = pow(.5+.5*cos(theta*3.+r*7.),6.);
	float ripple = pow(.5+.5*cos(theta*2.-r*14.+TIME*2.7),7.);
	vec3 ice = vec3(.34,.83,1.);
	vec3 violet = vec3(.43,.11,1.);
	vec3 magic = mix(violet,ice,arc);
	ALBEDO = c*tint*energy*pulse + magic*(ring*1.6+.2+arc*.83)*smoothstep(.15,.83,r)
		+ ice*(ripple*.34*max(0.,1.-r)+.7*exp(-r*6.));
}
