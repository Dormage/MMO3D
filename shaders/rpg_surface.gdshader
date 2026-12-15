shader_type canvas_item;
render_mode unshaded;
uniform vec2 extent;
uniform int kind; // 0 timber case, 1 recessed leather, 2 vellum, 3 portrait niche

float hash(vec2 p) {
	vec3 q=fract(p.xyx*vec3(.1031,.103,.0973));
	q+=dot(q,q.yzx+33.33);
	return fract((q.x+q.y)*q.z);
}
float noise(vec2 p) {
	vec2 f=smoothstep(vec2(0.),vec2(1.),fract(p));
	vec2 i=floor(p);
	return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
void fragment() {
	vec2 p=UV*extent;
	vec2 q=min(p,extent-p);
	float d=min(min(q.x,q.y),(q.x+q.y-9.)*.7071);
	float grit=hash(floor(p*.87))-.5;
	float patina=noise(p*.026)-.5;
	vec3 brass=mix(vec3(.48,.255,.096),vec3(.98,.787,.409),.5+.25*sin(p.x*.018+p.y*.014)+.25*cos(d*2.7));
	brass+=patina*.13+grit*.055;
	vec3 col;
	if(kind==0) {
		vec2 timber=q.x<min(18.,q.y)?p.yx:p;
		float y=timber.y+8.*noise(timber*vec2(.009,.039))+1.8*sin(timber.x*.04);
		float grain=noise(vec2(.027*timber.x,y*.55))-.5;
		float broad=noise(vec2(.009*timber.x,y*.08));
		float seam=mod(timber.y,54.);
		col=mix(vec3(.18,.072,.036),vec3(.42,.207,.092),broad);
		col+=vec3(.18,.118,.074)*(grain+.2*sin(y*2.4)+patina*.37+grit*.25);
		col*=.76+.24*smoothstep(0.,6.,seam);
		if(seam<1.) col*=.5;
		if(seam>53.) col+=.05;
		if(d<18.) col*=1.24;
		if(d<3. || abs(d-16.)<2.) col*=.29;
		if(abs(d-4.5)<2. || abs(d-14.)<1.) col=brass;
		if(d>17.) col*=.65+.35*smoothstep(17.,31.,d);
		float corner=min(q.x+q.y, min(q.x*4.+q.y,q.y*4.+q.x)-18.);
		if(d>3. && corner<33.) col=brass*(.62+.38*smoothstep(0.,3.,33.-corner));
		float pin=length(q-vec2(14.));
		if(pin<5.4) col=vec3(.153,.061,.03);
		if(pin<4.) col=brass*clamp(1.33-length(q-vec2(12.,13.))*.19,.39,1.22);
	} else {
		float rim=1.-smoothstep(3.,25.,d);
		if(kind==2) {
			col=vec3(.925,.796,.555)+vec3(.093,.14,.18)*(patina+.23*grit-.71*rim);
		} else {
			col=vec3(.183,.092,.057)+.044*patina+.024*grit;
			if(kind==3) {
				col+=vec3(.23,.162,.083)*pow(max(0.,1.-length((UV-vec2(.50,.45))*1.89)),1.28);
			}
			col*=1.-rim*.47;
		}
		if(d<2.8) col=brass*.83;
		if(d<1.6) col=vec3(.105,.055,.024);
	}
	COLOR=vec4(col,smoothstep(-.5,.5,d));
}
