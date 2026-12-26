shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
uniform sampler2D field : filter_linear_mipmap,repeat_disable;
uniform vec3 pigment;
uniform int kind;
uniform vec4 sunfall; // world XZ, radius, cast phase or seconds after impact
varying vec3 w;
void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	if (kind==5 && w.y>2.95) {
		// The hanging fringe of the two caravan awnings.
		float a=abs(w.z-20.);
		float b=abs(w.z+16.);
		if (min(a,b)<2.57 && (abs(w.x-30.)<3.12 || abs(w.x+54.)<3.12)) {
			VERTEX.z+=.116*sin(w.x*2.7+TIME*3.47)*(1.-smoothstep(3.,3.8,w.y));
		}
	}
}

void fragment() {
	vec3 n=abs((INV_VIEW_MATRIX*vec4(NORMAL,0.)).xyz);
	vec2 plane=n.y>.72 ? w.xz : vec2(n.x>n.z?w.z:w.x,w.y);
	vec4 g=texture(grain,plane*.169);
	vec4 fine=texture(grain,plane*.527);
	float vent=texture(field,w.xz/256.+.5).b;
	float fracture=1.-smoothstep(.02,.104,g.b);
	float wear=g.r*.72+.28*fine.r;
	vec3 c=pigment*(.67+.55*wear+.16*fine.a);
	vec3 glow=vec3(0.);
	if (kind==0) {
		// Iron-rich strata change from rust to purple in the shadowed cuts.
		float band=w.y*3.5+g.r*1.7+sin(w.x*.89+w.z*.6)*.61;
		float strata=smoothstep(.38,.57,fract(band))*.14+.06*sin(band*4.);
		c*=.911+strata-.34*fracture;
		c=mix(c,vec3(.23,.122,.144),.34*(1.-n.y));
		c+=vec3(.093,.066,.034)*smoothstep(.72,.95,n.y);
	} else if (kind==1) {
		c*=.82+.36*n.y+.24*fine.a;
		c=mix(c,vec3(.103,.263,.236),smoothstep(.69,.87,wear)*.62);
	} else if (kind==2) {
		glow=c*(.48+.13*sin(TIME*1.7+w.x+w.z));
	} else if (kind==3) {
		c*=.73+.24*g.r+.22*g.g;
		glow=vec3(1.49,.348,.016)*smoothstep(.36,.71,vent)*(.29+.83*fracture)*(1.-smoothstep(.06,1.37,w.y));
	} else if (kind==4) {
		c*=.68+.54*g.a-.39*fracture;
	} else if (kind==5) {
		float binding=1.-smoothstep(.011,.026,abs(fract(w.x*1.667)-.5));
		c*=.73+.37*fine.a;
		if (abs(w.z-20.)<2.6 || abs(w.z+16.)<2.6) {
			float thread=step(.73,cos(w.x*23.))*step(.62,cos(w.y*26.+w.z*7.));
			c+=vec3(.26,.163,.042)*(.36*binding+thread);
		}
	} else if (kind==6) {
		// Both the old white-hot shrine and the lake's vertical rim.
		c=vec3(.046,.016,.034);
		glow=mix(vec3(.282,.019,.012),vec3(.967,.34,.042),clamp(.24+g.r*.68+.2*sin(TIME*1.72+w.x+g.a*3.),0.,1.));
	} else if (kind==7) {
		c*=.88+.09*sin(plane.x*37.+g.r)+.19*wear;
	}
	float base=1.-smoothstep(.02,.68,w.y);
	c*=1.-.24*base;
	ALBEDO=c*.81;
	EMISSION=c*.34+vec3(.052,.04,.055)+glow+
		vec3(.254,.048,.005)*smoothstep(.31,.761,vent)*(1.-smoothstep(.15,2.4,w.y));
	ROUGHNESS=.78;

	vec2 delta=w.xz-sunfall.xy;
	if(sunfall.z>0. && dot(delta,delta)<sunfall.z*sunfall.z*1.96){
		float d=length(delta)/sunfall.z;
		float t=sunfall.w;
		float eclipse=smoothstep(-.88,-.22,t)*(1.-smoothstep(.0,.24,t));
		float falloff=1.-smoothstep(.66,1.4,d);
		ALBEDO*=mix(vec3(1.),vec3(.12,.13,.29),falloff*eclipse);
		EMISSION*=1.-.7*falloff*eclipse;
		float front=smoothstep(-.013,.064,t-.21*d);
		float heatwave=front*falloff*(1.-smoothstep(.29,1.92,t));
		EMISSION+=heatwave*vec3(1.47,.226,.017)*(.39+.91*fracture)*(.32+.68*abs(n.y));
	}
}
