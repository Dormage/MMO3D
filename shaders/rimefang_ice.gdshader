shader_type spatial;
render_mode cull_disabled;
uniform bool wing;
uniform vec2 pulse = vec2(0.);
varying vec3 local;

void vertex() {
	local = VERTEX;
}

void fragment() {
	if (!FRONT_FACING) NORMAL=-NORMAL;
	float rim=pow(1.-clamp(dot(NORMAL,VIEW),0.,1.),2.);
	vec3 mint=vec3(.31,.98,.92);
	vec3 violet=vec3(.25,.36,.95);
	float flash=pulse.y;
	if (wing) {
		// Each panel is its own fan of hoarfrost. The ice grows from
		// the scalloped lower edge towards the wrist during the howl.
		float x=1.-UV.x;
		float y=abs(UV.y-.5);
		float edge=abs(x-.032-.015*sin(y*13.));
		float depth=x+.61*y;
		float branch=abs(fract((x-y*.76)*8.+.047*sin(84.*y))-.5);
		float vein=1.-smoothstep(.012,.05+fwidth(branch),branch);
		float line=1.-smoothstep(.01,.02+fwidth(y),y);
		float trunk=line+vein*(1.-smoothstep(.0,.22+.17*flash,y));
		float snow=1.-smoothstep(.29+.49*flash,.56+.52*flash,depth);
		float lip=exp(-edge*36.);
		float frost=snow*(.33+.67*trunk)+.63*lip+.18*smoothstep(.35,.5,y);
		ALBEDO=mix(vec3(.045,.047,.145),vec3(.28,.65,.82),frost);
		METALLIC=.19;
		ROUGHNESS=.42;
		EMISSION=(violet*.35+mint*(.23+flash*.57))*frost+violet*(.12*rim+.1*flash);
	} else {
		// Darken the facets that turn away from the sky, with a bright
		// glint travelling through the horn and along the stacked plates.
		vec3 reflected=reflect(-VIEW,NORMAL);
		float highlight=pow(max(0.,dot(reflected,normalize(vec3(-.25,.84,.48)))),12.);
		float plane=dot(local,vec3(.39,.66,-.83));
		float cut=abs(fract(plane-pulse.x*2.)-.5);
		float sheen=1.-smoothstep(.0,.081+fwidth(plane),cut);
		float face=.5+.5*reflected.y;
		ALBEDO=mix(vec3(.19,.31,.59),vec3(.63,.91,.99),face);
		METALLIC=.34;
		ROUGHNESS=.23;
		EMISSION=mix(violet,mint,face)*(.19+.28*rim+.38*highlight+.12*sheen
			+flash*(.24+.42*sheen+.26*rim));
	}
}
