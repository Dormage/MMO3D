shader_type spatial;
render_mode cull_disabled;

// The ribs each span one UV panel. Current runs from the wrist (u=0)
// to the scalloped trailing edge, with the same phase on both wings.
uniform float wind;
uniform float charge;
uniform float life = 1.;
uniform bool brass;

void fragment() {
	if (!FRONT_FACING) NORMAL = -NORMAL;
	float rim = pow(1.-clamp(dot(NORMAL,VIEW),0.,1.),2.);
	if (brass) {
		float gleam = pow(max(0.,dot(reflect(-VIEW,NORMAL),normalize(vec3(.39,.8,.44)))),9.);
		ALBEDO = vec3(.97,.64,.19);
		METALLIC = .42;
		ROUGHNESS = .29;
		EMISSION = vec3(1.,.73,.27)*(.29+.22*rim+.52*gleam+.23*charge)*life;
	} else {
		float u = UV.x;
		float v = abs(UV.y-.5)*2.;
		float arch = u-.115*v*v;
		float branch = abs(fract(4.*u+.69*v+.094*sin(24.*u+8.*v))-.5);
		float vein = (1.-smoothstep(.007,.028+fwidth(branch),branch))*v;
		float lip = 1.-smoothstep(.0,.048,1.-u);
		float stripe = abs(fract(arch-wind)-.5);
		float ripple = 1.-smoothstep(.0,.085,stripe);
		float mark = abs(abs(u-.736)*6.8+v*1.22-.79);
		float sigil = (1.-smoothstep(.014,.064+fwidth(mark),mark));
		float gem = 1.-smoothstep(.31,.38,abs(u-.736)*7.1+v*1.56);
		float trim = (1.-smoothstep(.003,.023+fwidth(arch),abs(arch-.91)))+.6*lip;
		float shade = (.21+.79*u)*(1.-.56*v*v);
		ALBEDO = mix(vec3(.014,.018,.116),vec3(.014,.288,.39),shade);
		ROUGHNESS = .43;
		vec3 tide = vec3(.036,.71,1.);
		vec3 gold = vec3(1.,.51,.13);
		float flow = .055+.32*ripple*charge+.18*charge;
		EMISSION = life*(tide*(shade*(flow+.13*rim)+vein*(.099+.31*charge)+gem*(.26+.78*charge))
			+mix(tide,gold,.78)*(sigil+trim)*(.29+.29*charge));
	}
}
