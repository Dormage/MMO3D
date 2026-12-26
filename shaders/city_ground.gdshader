shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform sampler2D fields : filter_linear_mipmap,repeat_disable;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
uniform sampler2D blocks : filter_linear_mipmap,repeat_enable;
uniform sampler2D cloud : filter_linear_mipmap,repeat_enable;
uniform sampler2D shade : hint_default_black,filter_linear_mipmap,repeat_disable;
uniform sampler2D stone : filter_linear_mipmap,repeat_enable;
uniform bool simple = false;
uniform vec4 reckoning; // XZ, radius, seconds from impact
varying vec3 world;
void vertex(){world=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;}
void fragment(){
	vec2 p=world.xz;
	vec2 f=texture(cloud,p*0.047).rg;
	vec3 mask=texture(fields,0.5+(p+(f-0.5)*1.5)/410.0).rgb;
	float dirt=texture(grain,p*0.29).r;
	float patch=texture(cloud,p*0.012).r;
	float basalt=smoothstep(119.0,155.0,-p.y+patch*11.0)*smoothstep(55.0,107.0,p.x);
	float shore=1.0-smoothstep(-4.9,-2.5,world.y);
	vec4 grit=texture(stone,p*.124);
	vec3 meadow=mix(vec3(.073,.112,.119),vec3(.24,.236,.127),.71*patch+.29*grit.r);
	vec3 soil=mix(vec3(.236,.161,.152),meadow,smoothstep(0.06,0.92,mask.b));
	soil=mix(soil,vec3(0.145,0.21,0.18),shore);
	soil=mix(soil,vec3(0.19,0.14,0.17),basalt);
	// A worn spur joins the west steps to the old forest track.
	float west = smoothstep(-113.0,-102.0,p.x)*(1.0-smoothstep(-74.0,-69.0,p.x));
	float lane = p.y+29.0+34.0*smoothstep(72.0,105.0,-p.x);
	float verge = west*(1.0-smoothstep(1.7,3.8,abs(lane)+f.r-.5));
	mask.r = max(mask.r,verge);
	float path=smoothstep(0.06,0.95,mask.r+0.29*(dirt-0.5));
	soil=mix(soil,vec3(.374,.258,.206)*(.65+.61*grit.b+.14*grit.g),path);
	float rut = 1.0-smoothstep(.04,.19,abs(abs(lane+.15*f.g)-.92));
	soil *= 1.0-.24*rut*verge;
	float mortar=texture(blocks,p*0.19).r;
	vec3 wall=mix(vec3(.115,.102,.127),vec3(.393,.39,.45),.51*mortar+.49*grit.a);
	wall*=.58+.57*grit.g;
	// Black-market paving. Wash soot into the joints and let weeds reclaim edges.
	float paved=smoothstep(.10,.85,mask.g);
	float grime=smoothstep(.26,.71,.56*f.g+.44*dirt);
	float cracks=1.0-smoothstep(.25,.55,mortar);
	float moss=grime*cracks*(1.0-smoothstep(.57,1.36,mask.g));
	wall*=mix(vec3(.94,.91,.86),vec3(.59,.62,.67),grime);
	wall=mix(wall,vec3(.115,.151,.078),moss*.78);
	soil=mix(soil,wall,paved);
	soil*=.52+.47*dirt+.17*f.x+.25*grit.b;
	float ao=texture(shade,(p+vec2(92.,120.))/192.).r;
	float damp=smoothstep(.593,.68,.44*f.r+.34*grit.r+.22*patch-.14*grit.g);
	vec3 sky=vec3(.086,.145,.227);
	if(!simple) {
		float shimmer=texture(cloud,p*.091+grit.b*.031+vec2(TIME*.0061,.0)).g;
		sky*=.47+smoothstep(.41,.69,shimmer);
	}
	soil*=1.-.52*damp;
	ALBEDO=soil*(1.-.76*ao);
	EMISSION=(soil*vec3(.26,.296,.336)+vec3(.035,.042,.054)+damp*sky)*(1.-.72*ao);
	ROUGHNESS=0.93;
	// One pale ripple across the stone and a longer ink-black shadow.
	vec2 q=p-reckoning.xy;
	if(reckoning.z>0. && dot(q,q)<reckoning.z*reckoning.z){
		float t=reckoning.w;
		float r=length(q)/reckoning.z;
		float a=atan(q.y,q.x+.0001);
		float noise=textureLod(cloud,p*.174+f*.23-t*.041,1.).r;
		float d=r+.15*(noise-.5);
		float v=abs(sin(a*6.+1.78*noise+.34*sin(19.*r-t*5.)));
		float fissure=exp(-19.*v);
		float k=(1.-smoothstep(.65,1.,r+.19*(noise-.5)))*smoothstep(-.05,.08,t-.215*d);
		float pulse=exp(-12.*abs(t-.215*d-.054));
		float fading=k*(1.-smoothstep(.33,2.25,t));
		float ash=dot(ALBEDO,vec3(.21,.72,.07));
		ALBEDO=mix(ALBEDO,vec3(ash*.16),fading);
		EMISSION=mix(EMISSION,vec3(.012,.012,.021)+(.18+.43*pulse)*fissure+(.027+.024*v)*noise,fading);
		EMISSION+=vec3(.84,.88,1.)*k*pulse*(.24+.52*noise+.36*fissure);
	}
}
