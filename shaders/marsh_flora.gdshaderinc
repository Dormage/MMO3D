// The plants of tools/build_marsh_flora.py. UV2.x picks the surface:
// 0 bark, 1 leaf, 2 flesh, 3 glow, 4 eye, 5 stone, 6 bone, 7 grass.
#include "res://shaders/ambient_wind.gdshaderinc"
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
// Set by scripts/wetland_flora.gd; far below while the camera flies free.
uniform vec3 focus = vec3(0.,-900.,0.);
varying vec3 w;
varying vec3 foot;
varying vec3 local;
varying float kind;
varying vec4 tint;

void vertex() {
	local=VERTEX;
	kind=UV2.x;
	tint=INSTANCE_CUSTOM;
	foot=MODEL_MATRIX[3].xyz;
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	float loose=COLOR.a;
	float sway=breeze(foot.xz,TIME+tint.b*3.)*.9+.35*sin(TIME*2.3+tint.b*6.283+VERTEX.y*1.7);
	// Leaves flutter a little on their own beside the bend of the whole plant.
	vec3 push=vec3(sway*.085,0.,sway*.06)+NORMAL*sin(TIME*2.9+w.x*3.1+w.z*2.3)*.022;
	VERTEX+=(inverse(mat3(MODEL_MATRIX))*push)*loose*min(1.6,.45+VERTEX.y*.5);
}

void fragment() {
#ifdef TALL
	{
		// Thin out tall parts standing between the camera and the player.
		vec3 eye=(VIEW_MATRIX*vec4(focus+vec3(0.,1.,0.),1.)).xyz;
		vec2 at=VERTEX.xy/VERTEX.z*eye.z-eye.xy;
		float fade=(1.-smoothstep(.75,1.9,length(at)))*smoothstep(.1,.9,VERTEX.z-eye.z)*.8*step(-800.,focus.y);
		if(fract(dot(floor(FRAGCOORD.xy),vec2(.75488,.56984)))<fade) discard;
	}
#endif
	int k=int(kind+.5);
	vec3 up=VIEW_MATRIX[1].xyz;
	vec3 n=normalize(NORMAL);
	bool blade=k==1 || k==7;
	if(blade && dot(n,up)<0.) n=-n;
	vec3 c=COLOR.rgb;
	vec4 g=texture(grain,(local.xz+local.yy*vec2(.37,.61)+tint.b*3.7)*.42);
	vec4 fine=texture(grain,(local.xz+local.yy*vec2(.51,.29)+tint.b)*1.3);
	vec3 light=vec3(0.);
	float rough=.82;
	float shine=.18;
	if(k==1) {
		// Midrib, swept side veins and the lighter fields between them.
		float u=abs(UV.x);
		float rib=1.-smoothstep(.035,.1,u);
		float phase=(UV.y*9.-u*1.5);
		float side=1.-smoothstep(.06,.17,abs(fract(phase)-.5)*(1.+u));
		float quilt=sin(fract(phase+.5)*PI);
		c*=.92+.44*quilt*(1.-u*.35);
		c=mix(c,c*1.55+vec3(.05,.07,.03),clamp(rib+side*.6*(1.-u*.7),0.,1.));
		c*=.86+.3*fine.r;
		shine=.34;
		rough=.5;
	} else if(k==7) {
		c*=1.08+.28*g.r;
		c=mix(c,c*1.3,1.-smoothstep(.1,.35,abs(UV.x)));
	} else if(k==0) {
		float cord=.5+.5*sin(UV.x*22.+g.r*7.+UV.y*3.);
		c*=.66+.36*cord+.3*fine.r;
	} else if(k==2) {
		float spot=smoothstep(.56,.66,fine.r+.2*(g.r-.5));
		c=mix(c*(.84+.25*g.r),c*1.45+.05,spot*.7);
		shine=.42;
		rough=.42;
	} else if(k==3) {
		light=c*c*(1.05+.35*sin(TIME*1.7+tint.b*6.283+foot.x))*(.7+.5*fine.r);
	} else if(k==4) {
		float r=length(UV);
		float ang=atan(UV.y,UV.x+.0001);
		vec3 iris=mix(c*1.25,c*.42,smoothstep(.2,.62,r))*(.82+.28*sin(ang*17.));
		c=mix(iris,vec3(.93,.9,.8)*(.9+.1*g.r),smoothstep(.6,.68,r));
		c=mix(vec3(.02,.025,.035),c,smoothstep(.24,.3,r));
		c+=vec3(.9)*(1.-smoothstep(.09,.15,length(UV-vec2(-.24,-.26))));
		light=c*c*.22;
		shine=.6;
		rough=.2;
	} else if(k==5) {
		float crack=smoothstep(.05,.2,g.b);
		c*=(.62+.4*crack)*(.75+.5*fine.r);
	} else if(k==6) {
		c*=.72+.42*fine.r*smoothstep(-.1,.3,local.y+.25);
		c=mix(c,vec3(.27,.36,.24),(1.-smoothstep(.0,.35,local.y))*.45*g.r);
	}
	// Each plant leans a little cooler, warmer, darker or lighter.
	if(k!=3 && k!=4 && k!=6) {
		c*=.86+.3*tint.r;
		c=mix(c,c*vec3(1.13,1.03,.8),tint.g);
	}
	// Dusk under the leaves, last light on the crown.
	float root=smoothstep(-.05,.62,w.y-foot.y);
	c*=.74+.26*root;
	c=pow(max(c,vec3(0.)),vec3(1.5));
	NORMAL=normalize(mix(n,up,blade?.32:.12));
	float rim=pow(1.-clamp(abs(dot(n,VIEW)),0.,1.),3.);
	ALBEDO=c*.84;
	EMISSION=c*.26+c*rim*.55+light+vec3(.004,.009,.012);
	ROUGHNESS=rough;
	SPECULAR=shine;
}
