shader_type spatial;
render_mode unshaded, cull_disabled;

// One opaque pass for bone, brass, shadow and spectral enamel. UV.x
// carries the intensity of the luminous inlay on each facet.
void fragment() {
	vec3 n = FRONT_FACING ? NORMAL : -NORMAL;
	float key = .57 + .46 * dot(n,vec3(-.35,.8,.42));
	float edge = 1. - abs(dot(VIEW,n));
	ALBEDO = COLOR.rgb * key + vec3(.034,.12,.17) * edge * edge;
	EMISSION = COLOR.rgb * UV.x + vec3(.08,.31,.26) * max(0., UV.x-.45);
}
