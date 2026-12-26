shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
uniform float age;
varying flat vec4 plume;

void vertex(){
	float kind=INSTANCE_CUSTOM.x;
	float seed=INSTANCE_CUSTOM.y;
	float size=INSTANCE_CUSTOM.z;
	float a=INSTANCE_CUSTOM.w;
	vec3 pos=MODEL_MATRIX[3].xyz;
	vec2 span;
	float alpha;
	float t=age;
	if(kind<.5){
		// Sand curves up into the palms, tightening towards the release.
		float u=fract(t*1.41+seed);
		float spin=a+t*t*4.8+u;
		pos.xz+=vec2(cos(spin),sin(spin))*(5.25-2.95*u)*size;
		pos.y+=.39+u*u*3.1*size;
		span=vec2(4.75,2.18)*size;
		alpha=.87*sin(PI*u)*smoothstep(.01,.34,t)*(1.-smoothstep(.82,1.,t));
	}else if(kind<1.5){
		t-=.078+.25*seed;
		float heat=smoothstep(.0,.11,t)*(1.-smoothstep(.48,1.13+.39*seed,t));
		float h=(1.68+1.57*seed)*size*(.35+.65*heat);
		pos.y+=h*.38;
		span=vec2(size*(1.68+seed),h);
		alpha=heat;
	}else if(kind<2.5){
		float u=clamp(t/(1.14+.41*seed),0.,1.);
		pos.xz+=vec2(cos(a),sin(a))*size*3.48*(1.-pow(1.-u,4.));
		pos.y+=size*(.35+u*(1.-u)*5.5);
		span=vec2(5.4,3.8)*size*(.35+u*1.45);
		alpha=.83*smoothstep(.01,.17,u)*(1.-smoothstep(.23,1.,u));
	}else{
		t-=.63+.46*seed;
		float u=clamp(t/3.1,0.,1.);
		pos+=vec3(2.15*u*u+.34*u*sin(a+4.*t),.31+2.55*u,-.81*u);
		span=vec2(1.47+2.03*u,2.4+3.26*u)*size;
		alpha=.69*smoothstep(.0,.21,u)*(1.-smoothstep(.51,1.,u));
	}
	plume=vec4(kind,seed,alpha,t);
	vec4 view=VIEW_MATRIX*vec4(pos,1.);
	view.xy+=VERTEX.xy*span;
	POSITION=PROJECTION_MATRIX*view;
}

void fragment(){
	if(plume.z<.002) discard;
	vec2 q=UV*2.-1.;
	float t=plume.w;
	float seed=plume.y;
	bool fire=plume.x>.5 && plume.x<1.5;
	vec2 uv=UV*vec2(.31,.41)+vec2(seed-.08*t,seed*4.+t*(fire?.84:.19));
	float n=texture(vapor,uv).r*.68+texture(vapor,uv*2.87+vec2(.16*t,.0)).g*.32;
	float limit=1.-smoothstep(.68,1.,max(abs(q.x),abs(q.y)));
	if(fire){
		float h=1.-UV.y;
		float x=q.x-.32*h*sin(t*16.+seed*21.+h*5.);
		float f=1.04-h-abs(x)*(.72+h*.7)+(n-.5)*1.95;
		ALBEDO=mix(vec3(1.,.04,.002),vec3(2.,.57,.013),smoothstep(.04,.44,f));
		ALBEDO+=vec3(1.2,1.24,.49)*smoothstep(.41,.9,f);
		ALPHA=limit*plume.z*smoothstep(-.16,.19,f);
	}else{
		float puff=n*(plume.x>2.5?1.54:1.75)-.68*dot(q,q);
		vec3 low=plume.x>2.5?vec3(.039,.023,.032):vec3(.63,.28,.085);
		vec3 high=plume.x>2.5?vec3(.42,.34,.30):vec3(1.63,1.13,.61);
		ALBEDO=mix(low,high,smoothstep(.15,.83,n-.12*q.y));
		ALPHA=limit*plume.z*smoothstep(.05,.81,puff);
	}
}
