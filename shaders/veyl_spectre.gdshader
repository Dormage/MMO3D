shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
uniform float age;
varying flat float strength;
void vertex() {
	float t=clamp((age-INSTANCE_CUSTOM.x)/INSTANCE_CUSTOM.y,0.,1.);
	float s=INSTANCE_CUSTOM.z;
	float turn=INSTANCE_CUSTOM.w;
	float wake=smoothstep(.0,.21,t);
	strength=wake*(1.-smoothstep(.55,1.,t));
	// Rise through the paving, pitch up and fall apart into the dark.
	float a=-.28-.59*t;
	mat2 pitch=mat2(vec2(cos(a),sin(a)),vec2(-sin(a),cos(a)));
	VERTEX.yz=pitch*VERTEX.yz;
	NORMAL.yz=pitch*NORMAL.yz;
	VERTEX*=s*(.47+.53*wake);
	VERTEX.y+=-.56*s+s*(1.4*wake+2.55*t*t);
	VERTEX.xz+=vec2(sin(turn+5.*t),cos(turn+4.*t))*t*.68;
}
void fragment() {
	float d=fract(dot(floor(FRAGCOORD.xy),vec2(.75488,.56984)));
	if(strength<.001 || d>strength) discard;
	float rim=pow(max(0.,1.-abs(dot(NORMAL,VIEW))),1.7);
	float eyes=step(1.9,UV.x);
	float bone=smoothstep(.01,.5,UV.x);
	vec3 black=vec3(.004,.003,.012);
	ALBEDO=black+vec3(.63,.67,.8)*(.162*bone+.91*rim+eyes*3.1)*strength;
}
