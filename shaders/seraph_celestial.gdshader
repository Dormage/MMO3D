shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, blend_add;
uniform float charge;
uniform float phase;
uniform bool eclipse;
uniform float fade;
uniform int layer;
const vec3 sun = vec3(1.,.51,.115);
const vec3 dusk = vec3(.73,.14,1.);
const vec3 dawn = vec3(1.,.87,.55);

float stroke(float d) {
	return exp(-abs(d)*330.)+.33*exp(-abs(d)*83.);
}
float glint(vec2 p) {
	vec2 q=abs(p);
	return exp(-length(p)*9.)+exp(-min(q.x,q.y)*126.-max(q.x,q.y)*4.5);
}
void vertex() {
	if (layer==2 || layer==3) {
		float side = layer==2 ? -1. : 1.;
		float a = phase*9.5 - UV.x*4.85 + side*1.57;
		float r = 2.26 + .56*sin(UV.x*3.14) + phase*.25;
		VERTEX = vec3(cos(a)*r, .48+UV.x*3.75+.3*sin(a*2.)+(UV.y-.5)*.51,sin(a)*r);
	}
}
void fragment() {
	vec2 p=(UV-.5)*2.;
	float r=length(p);
	float a=atan(p.y,p.x+.00001);
	float burst = smoothstep(.49,.59,phase)*(1.-smoothstep(.59,.82,phase));
	vec3 col=vec3(0.);
	if(layer==0) {
		// Double zodiac, a ring of kites and a wave that reaches the rim on impact.
		float theta=a+TIME*.078+phase*1.04;
		float k=6.283185/18.;
		vec2 q=vec2(cos(mod(theta,k)-k*.5),sin(mod(theta,k)-k*.5))*r;
		float glyph=abs(q.x-.733)+.91*abs(q.y)-.078;
		float line=stroke(r-.63)+stroke(r-.843)+.45*stroke(r-.86);
		float rays=pow(max(0.,cos(theta*108.)),9.)*smoothstep(.768,.814,r)*(1.-smoothstep(.828,.841,r));
		float petals=stroke(r-.57-.1*cos(a*9.-TIME*.44));
		col=sun*(line+.74*rays)+dawn*stroke(glyph)+dusk*petals;
		col*=.13+charge*.94;
		col+=mix(dusk,dawn,burst)*charge*1.84*stroke(r-.94*smoothstep(.33,.63,phase));
		col+=mix(dusk,sun,.5+.5*cos(a*3.))*.19*charge*exp(-abs(r-.73)*6.);
	} else if(layer==1) {
		float radius=.53+.063*charge;
		float h=r-radius;
		float spikes=pow(.5+.5*cos(a*24.-TIME*.64),16.);
		float rays=.63+.25*sin(a*19.+TIME*.9)+.12*sin(51.*a+TIME*1.7);
		col=mix(dusk,sun,smoothstep(-.4,.4,p.x))*(.36*exp(-abs(h)*8.)+stroke(h)+.38*stroke(h-.035));
		col+=dawn*(.17+.37*burst)*rays*exp(-abs(h)*9.)*(.84+spikes*3.);
		vec2 q=p+vec2(0,radius);
		vec2 diag=vec2(q.x-q.y,q.x+q.y)*.7071;
		float beams=glint(q*1.26)+.55*glint(diag*1.84);
		col+=dawn*(.46+burst*.79)*beams;
		col*=smoothstep(.08,.47,r)*(1.-smoothstep(.73,.982,r));
		col*=.68+charge;
	} else if(layer==4) {
		col=dawn*glint(p)*2.1+sun*exp(-length(p)*5.);
		col*=(.11+charge*.83)*(1.-smoothstep(.64,.99,r));
	} else {
		float v=UV.y-.5;
		float streak=exp(-abs(v)*30.)+.31*exp(-abs(v)*8.);
		streak+=.6*exp(-abs(v+.21*sin(UV.x*13.+phase*9.))*60.);
		col=(layer==2?dusk:sun)*streak*1.45*charge*smoothstep(.02,.31,UV.x)*(1.-smoothstep(.72,1.,UV.x));
	}
	if (eclipse) {
		col=mix(col,col.bgr,.57)+vec3(.62,.025,.27)*length(col);
		if(layer==1) {
			col+=vec3(.92,.07,.29)*stroke(r-.77)*(.89+.5*cos(a*12.+TIME*2.));
		}
	}
	ALBEDO=col;
	ALPHA=fade;
}
