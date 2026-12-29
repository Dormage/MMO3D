// The spine supplies the root transform. Distal joints trail the downstroke.
uniform float clock = 0.0;
uniform float unfold = 1.0;
uniform float beat = 0.0;
uniform float stride = 0.0;
uniform vec3 arc : source_color;

vec3 stroke_position(vec3 rest) {
	vec3 pos = rest;
	float reach = abs(rest.x);
	float phase = clock - reach * 0.62;
	float stroke = (sin(phase) + 0.17 * sin(phase * 2.0)) * beat;
	float sweep = 0.72 * (1.0 - unfold) + 0.19 * stride;
	float angle = 0.23 * stroke - sweep;
	float s = sin(angle);
	float c = cos(angle);
	pos.x = sign(rest.x) * (reach * c - rest.y * s) * mix(0.52,1.0,unfold);
	pos.y = rest.y * c + reach * s;
	pos.z -= reach * (sweep * 0.64 + 0.16 * stroke + 0.032 * sin(phase * 2.0));
	return pos;
}
