// Portraits have a transparent background, where added light also counts as
// coverage and unlit parts of a glow turn black. Move the falloff into ALPHA.
// Over a solid scene the result is the same light as before.
void cover(inout vec3 light, inout float alpha) {
	float peak = clamp(max(light.r,max(light.g,light.b)),0.0001,1.);
	light /= peak;
	alpha *= peak;
}
