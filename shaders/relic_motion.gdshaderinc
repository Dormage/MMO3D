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

// ViewCutaway excludes the patch and shell layers and clips nearby scenery.
// The raised part of a wing can cross that same near plane. Keep its screen
// coordinates and compress only its nearest depths into a narrow band just
// inside the reveal camera. Preserve depth order between membrane and glints.
const uint CUTAWAY_EXCLUDED = (1u << 18u) | (1u << 19u);
const float NEAR_BAND = 0.04;

vec4 relic_clip(vec4 clip, uint layers) {
	if ((layers & CUTAWAY_EXCLUDED) == 0u && clip.w > 0.) {
		float depth = clip.z/clip.w;
		float start = 1.0 - NEAR_BAND;
		if (depth > start) {
			clip.z = clip.w * (1.0 - NEAR_BAND / (1.0 + (depth - start) / NEAR_BAND));
		}
	}
	return clip;
}
