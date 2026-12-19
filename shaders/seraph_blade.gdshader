shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
varying vec4 energy;
varying float spine;

void vertex() {
	energy=INSTANCE_CUSTOM;
	spine=abs(VERTEX.x);
}

void fragment() {
	vec3 solar=mix(vec3(1.,.51,.045),vec3(1.,.055,.16),energy.w);
	vec3 lunar=mix(vec3(.33,.096,1.),vec3(.69,.09,1.),energy.w);
	vec3 tint=mix(solar,lunar,energy.x);
	float facet=fract(UV.x+.5);
	float wave=exp(-abs(UV.y-3.5*(1.-energy.y))*5.);
	float bevel=smoothstep(.096,.14,spine);
	float heart=exp(-spine*64.);
	vec3 col=tint*(.16+facet*1.32)+vec3(.24,.24,.38)*facet;
	col+=vec3(.91,.74,.52)*(bevel+heart);
	if (UV.x>2.5) {
		col=mix(lunar,solar,energy.x)*(.32+facet)+vec3(.47)*heart;
	}else if (UV.x>1.5) {
		col=vec3(.94,.48,.085)*(.14+1.36*facet);
	}
	ALBEDO=col+energy.y*(wave*.62+energy.z*.13)*vec3(1.,.86,.75);
}
