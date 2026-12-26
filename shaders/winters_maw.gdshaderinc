// Centre XZ, radius and seconds since impact. Zero radius leaves the map untouched.
uniform vec4 winter = vec4(0.);
float rime(vec3 point, float grain, bool wood) {
	if (winter.z <= 0.) return 0.;
	vec2 offset = point.xz - winter.xy;
	float r = length(offset) / winter.z;
	if (r > 1.) return 0.;
	float branch = wood ? clamp(.048*point.y,0.,.39) : 0.;
	float front = winter.w*2.6 - r - branch;
	float fringe = grain*.22 + .05*sin(6.*offset.x+sin(7.*offset.y));
	float ice = smoothstep(-.12,.15,front+fringe) * (1.-smoothstep(.64,1.,r+.1-fringe));
	return ice * (1.-smoothstep(2.1,4.,winter.w+.46*r-fringe));
}
