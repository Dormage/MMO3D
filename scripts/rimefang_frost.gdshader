shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
uniform float phase;
uniform bool burst;
uniform bool maw;

float stroke(float v, float width, float aa) {
	return 1.-smoothstep(width,width+aa,abs(v));
}

void fragment() {
	vec2 p=UV*2.-1.;
	float r=length(p);
	float a=atan(p.x,p.y+.00001);
	float aa=max(.002,fwidth(r));
	float age=burst?phase:0.;
	float charge=burst?1.:clamp(phase+1.,0.,1.);
	float flash=burst?exp(-6.3*age):0.;
	float rim=stroke(r-.989,.007,aa);
	float lip=exp(-19.*abs(r-.967));
	float ripple=sin(13.*p.x+sin(11.*p.y+phase*2.))+sin(19.*p.y-9.*p.x+phase*3.);
	float progress=burst?min(1.,age*2.4):charge;
	float front=burst!=maw?progress:1.-progress;
	float wave=exp(-30.*abs(r-front))*(burst?1.:.52);
	// Subdivide the six radial fissures into branching frost crystals.
	float angle=mod(a+PI/6.,PI/3.)-PI/6.;
	vec2 q=vec2(cos(angle),abs(sin(angle)))*r;
	float cleft=.023*sin(36.*r+2.*a)+.011*sin(81.*r-5.*a)+.005*sin(155.*r);
	float seam=sin(angle)*r+cleft;
	float split=abs(fract(3.2*(q.x-.73*q.y+cleft)+.2*sin(7.*a))-.5)/3.2;
	float veins=stroke(seam,.004,aa)+stroke(split,.002,aa)*(1.-smoothstep(.059,.19,q.y));
	float grow=smoothstep(.0,.13,charge)*(1.-smoothstep(charge,charge+.08,r));
	float marks=0.;
	if (maw) {
		// Match the exact 12 sockets and two longer canines of each jaw.
		float theta=abs(mod(a+PI*.5,PI)-PI*.5);
		float u=(theta/2.65+.5)*11.;
		float tooth=abs(fract(u+.5)-.5);
		float canine=1.-smoothstep(.38,.5,abs(u-8.));
		float spur=.08+.093*canine;
		float arc=stroke(r-.84,.006,aa);
		float fang=stroke((.84-r)/spur+tooth*3.-1.,.049,aa*6.)*step(r,.84);
		marks=(arc+fang)*(1.-smoothstep(1.33,1.43,theta));
		veins=veins*.57+stroke(.19*tooth+cleft,.002,aa)*smoothstep(.36,.8,r);
	} else {
		float rune=abs(abs(r-.75)+q.y*.63-.12);
		marks=stroke(rune,.005,aa)+stroke(r-.93,.004,aa)*step(.18,cos(18.*a));
	}
	float frost=abs(sin(9.*a+sin(21.*r+3.*a)*.68+cleft*19.));
	veins+=exp(-12.*frost)*smoothstep(.43,.58,r)*(burst?1.:.26*charge);
	float crack=veins*grow*(.56+.31*charge+flash)*smoothstep(.02,.21,r);
	float strength=rim+crack+marks*(.46+.33*charge)+wave;
	vec3 snow=vec3(.46,1.03,1.04);
	vec3 deep=vec3(.027,.039,.159);
	vec3 indigo=vec3(.176,.32,.78);
	vec3 cold=vec3(.043,.47,.74);
	ALBEDO=deep+indigo*(lip+flash*.57)+cold*(.16+.057*ripple+charge*.17+wave*.48)
		+snow*(rim+crack+wave*.65)+vec3(.48,.64,1.)*marks;
	ALPHA=min(1.,.24+.17*grow+.34*lip+strength+.33*flash)
		*(1.-smoothstep(.993,1.,r))*(1.-smoothstep(.33,.79,age));
}
