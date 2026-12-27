shader_type spatial;
render_mode cull_disabled, specular_disabled;
// Harvest trees and ore veins. Matches sanctum.gdshader, plus the bend of a
// struck trunk, a clean cut through the notch and a dissolve.
uniform vec2 sway;          // sideways bend at 1 m, model space
uniform float rustle;       // canopy shiver
uniform float low = -99.0;  // keep only what is above
uniform float high = 99.0;  // keep only what is below
uniform float fade;
uniform float heat;         // ore glows where it was just struck
varying vec3 spot;

void vertex() {
	spot = VERTEX;
	float h = max(VERTEX.y,0.0);
	VERTEX.xz += sway * pow(h,1.6);
	VERTEX.y -= dot(sway,sway) * h * h;
	float leaf = smoothstep(1.7,2.5,h) * rustle;
	VERTEX += leaf * vec3(sin(TIME * 31.0 + spot.y * 9.0 + spot.z * 5.0),sin(TIME * 37.0 + spot.x * 8.0),sin(TIME * 34.0 + spot.x * 6.0 + spot.y * 4.0));
}

float hash(vec3 p) { return fract(sin(dot(floor(p),vec3(12.99,78.23,37.72))) * 43758.55); }

void fragment() {
	// Splintered rather than sawn.
	float edge = spot.y + 0.045 * sin(spot.x * 41.0 + spot.z * 17.0) + 0.03 * sin(spot.z * 67.0);
	if (edge < low || edge > high || (fade > 0.0 && hash(spot * 14.0) < fade)) discard;
	bool wood = !FRONT_FACING && (low > -9.0 || high < 9.0) && spot.y < 1.6;
	if (!FRONT_FACING) NORMAL = -NORMAL;
	vec3 color = COLOR.rgb;
	float lit = 0.18 + UV.x;
	if (wood) {
		// The inside of the hollow mesh stands in for the pale heartwood.
		color = vec3(0.82,0.56,0.30) * (0.86 + 0.14 * sin(length(spot.xz) * 95.0));
		NORMAL = normalize((VIEW_MATRIX * vec4(0.0,1.0,0.0,0.0)).xyz);
		lit = 0.12;
	}
	ALBEDO = color;
	EMISSION = color * lit * (0.85 + 0.18*sin(TIME*2.0)) + vec3(1.0,0.45,0.12) * UV.x * heat;
}
