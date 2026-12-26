// Both the raised slate floor of the Hollow Court and the marsh beneath
// sample one world-space pool, including when a cast straddles the edge.
uniform vec4 blight; // centre XZ, radius, seconds after impact

void poison(vec2 p, inout vec3 albedo, inout vec3 emission, inout float roughness) {
	vec2 offset = p-blight.xy;
	if(blight.z>0. && dot(offset,offset)<blight.z*blight.z) {
		vec4 g=textureLod(grain,p*.055,1.3);
		vec4 small=textureLod(grain,p*.163,2.1);
		float age=blight.w;
		float r=length(offset)/blight.z;
		float d=r+.32*(small.r-.5)+.2*(g.r-.5);
		float a=atan(offset.y,offset.x+.0001);
		float front=age*2.42;
		float fade=1.-smoothstep(1.1,4.0,age);
		float wave=exp(-19.*abs(front-d))*(1.-smoothstep(.8,1.,r));
		float wet_edge=1.-smoothstep(.72,.99,d+.071*sin(8.*a+5.*d));
		float pool=wet_edge*smoothstep(.0,.18,front-d)*(1.-smoothstep(.86,1.,r))*fade;
		float swirl=textureLod(grain,p*.113+vec2(.012,-.018)*age+g.gr*.097,2.).b;
		float lace=1.-smoothstep(.01,.12,abs(swirl-.54+.18*sin(16.*r-age*4.+small.g*4.)));
		float stain=smoothstep(.23,.72,small.r*.58+swirl*.42+.16*lace);
		vec3 venom=mix(vec3(.008,.066,.011),vec3(.104,.82,.014),stain);
		albedo=mix(albedo,venom*.54,pool*.83);
		emission+=pool*(venom*.54+vec3(.31,.67,.031)*lace)+vec3(.56,1.6,.086)*wave;
		roughness=mix(roughness,.21,pool);
	}
}
