shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;

// Ice with a dark core, pearly shoulders and bright fracture edges.
// UV.x runs around a single facet. UV.y runs from socket to tip.
void fragment() {
	float t=UV.y;
	float x=UV.x;
	float cut=abs(fract(x*.52+t*3.1+COLOR.r*1.72)-.5);
	float fault=(1.-smoothstep(.0,.016+fwidth(cut),cut))*smoothstep(.14,.66,t);
	float edge=pow(abs(2.*x-1.),9.);
	float light=COLOR.r;
	vec3 base=mix(vec3(.046,.044,.19),vec3(.11,.18,.39),light);
	vec3 mid=mix(vec3(.08,.31,.64),vec3(.34,.95,1.),light);
	vec3 ice=mix(base,mid,smoothstep(.04,.68,t));
	ice=mix(ice,vec3(.91,.97,1.),smoothstep(.62+.22*light,1.,t));
	ALBEDO=ice+vec3(.32,.68,.83)*(.35*edge+.23*fault)*(.26+.74*t);
}
