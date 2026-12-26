shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_add, shadows_disabled;
uniform float age;
uniform float yaw;
varying vec2 point;

void vertex() {
	// Ground mesh axes are fixed in the world. Rotate the pattern back
	// into the cast frame, leaving the height samples on the terrain.
	point = mat2(vec2(cos(yaw),sin(yaw)),vec2(-sin(yaw),cos(yaw)))*VERTEX.xz;
}

void fragment() {
	float r = length(point);
	float front = clamp(age*1.72,0.,1.02);
	float spread = 1.-smoothstep(front-.12,front+.075,r);
	float arc = atan(point.x,point.y+.00001);
	float lane = arc+.11*sin(10.*r+arc*4.5);
	float filaments = pow(.5+.5*cos(lane*36.+sin(r*19.)*.95),5.);
	float cone = 1.-smoothstep(.31,.76,abs(arc));
	float bed = (.15+.83*cone)*(.34+.37*filaments);
	float ripple = .65+.35*sin(29.*r-5.*age+4.*sin(arc*12.));
	float edge = 1.-smoothstep(.82,.99,r);
	float fade = smoothstep(0.,.16,age)*(1.-smoothstep(1.33,3.32,age));
	vec3 hue = mix(vec3(.29,.033,.96),vec3(.024,.36,.95),.5+.5*sin(lane*14.+r*5.));
	ALBEDO = hue;
	ALPHA = spread*bed*edge*fade*ripple;
}
