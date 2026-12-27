shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
uniform sampler2D tiles : source_color, filter_linear_mipmap,repeat_disable;
uniform sampler2D sand : filter_linear_mipmap,repeat_enable;
uniform float west_gate = 0.0;
varying vec3 w;
varying flat vec2 tag;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	tag=round(UV2);
	if(tag.y==2.) {
		float sway=breeze(w.xz,TIME)+.37*sin(w.y*1.37+TIME*2.52);
		VERTEX.xz+=sway*vec2(.13,.05)*smoothstep(.2,7.,w.y);
	}
}

void fragment() {
	if (west_gate > 0.5) {
		// Runtime west gate: the rampart shell is one big mesh, so cut the
		// arch in world space and let the stone frame hide the cut edges.
		if (abs(w.x + 52.0) < 2.4 && w.y > -4.0 && abs(w.z) < 2.6) {
			if (w.y <= 0.2 || (w.y - 0.2) * (w.y - 0.2) + w.z * w.z < 2.6 * 2.6) {
				discard;
			}
		}
	}
	vec3 up=VIEW_MATRIX[1].xyz;
	if(!FRONT_FACING) NORMAL=-NORMAL;
	vec3 normal=abs(mat3(INV_VIEW_MATRIX)*NORMAL);
	float id=tag.x;
	int kind=int(tag.y);
	vec2 pixel=max(abs(dFdx(UV)),abs(dFdy(UV)))*224.;
	float lod=clamp(log2(max(.01,max(pixel.x,pixel.y))),0.,4.);
	vec2 uv=(vec2(mod(id,9.),floor(id/9.))+.0625+.875*fract(UV))/vec2(9.,8.);
	vec3 c=textureLod(tiles,uv,lod).rgb;
	vec2 p=normal.y>.64?w.xz:vec2(normal.x>normal.z?w.z:w.x,w.y);
	vec4 g=texture(sand,p*.124);
	vec3 glow=vec3(0.);
	float shine=0.;
	if(kind==1) {
		// Saturated block printed textiles, narrow gold threads and sun motifs.
		vec3 dye=mix(c,c*c,.6);
		if(id==11.) dye=vec3(.385,.125,.434);
		if(id==17.) dye=vec3(.047,.437,.418);
		if(id==12.) dye=vec3(.164,.454,.287);
		if(id==16.) dye=vec3(.927,.357,.069);
		if(id==39.) dye=vec3(.118,.316,.535);
		if(id==40.) dye=vec3(.701,.097,.225);
		vec2 f=abs(fract(p*(id==17. || id==39.?.83:1.04))-.5);
		float a=f.x+f.y;
		float b=id==16. || id==40. || id==39.?a*.803:max(max(f.x,f.y),a*.702);
		float width=clamp(fwidth(b),.006,.082);
		float ink=1.-smoothstep(.011,.011+width,min(abs(b-.27),abs(b-.35)));
		float pip=1.-smoothstep(.032,.032+width,a);
		float gold=(ink+pip)*(1.-smoothstep(.04,.081,width));
		c=mix(dye,vec3(1.,.675,.215),gold*.88)*(.74+.31*g.b+.23*g.r);
		glow=c*.28;
	} else if(kind==2) {
		c=mix(vec3(.054,.222,.212),vec3(.42,.628,.189),g.r*.77+.23*g.b);
		NORMAL=normalize(mix(NORMAL,up,.42));
	} else if(kind==3) {
		vec2 q=w.xz-vec2(0.,18.5);
		float t=TIME;
		vec4 a=texture(sand,w.xz*.19+vec2(.015,.031)*t);
		vec4 b=texture(sand,w.zx*.133-vec2(.029,.012)*t);
		float light=(1.-smoothstep(.11,.34,a.g))*(1.-smoothstep(.23,.66,b.g));
		float d=length(q);
		float wave=smoothstep(.83,1.,sin(d*19.+g.r*4.-t*3.1));
		c=mix(vec3(.018,.304,.418),vec3(.108,.773,.696),a.r*.76+b.r*.28);
		glow=c*.61+vec3(.69,1.,.96)*(.82*light+.19*wave);
	} else if(kind==4) {
		float age=1.-smoothstep(-.8,1.7,w.y+.58*g.r);
		c*=vec3(1.,.91,.775)*(.79+.22*g.r+.18*g.b);
		c=mix(c,c*vec3(.686,.385,.31),age*.8);
		// A dado of painted ceramic beneath the limewash.
		float course=abs(w.y-.811);
		if(course<.21 && normal.y<.3) {
			float line=abs(fract(p.x*3.6)-.5)+course*2.41;
			c=mix(vec3(.063,.356,.354),vec3(.911,.571,.135),step(.51,line)*.74+step(.17,course)*.26);
		}
	} else if(kind==5) {
		float scale=1.-smoothstep(.007,.082,abs(fract(w.y*3.21)-.5));
		c=mix(vec3(.014,.215,.282),vec3(.086,.608,.607),.82*g.r+.18*g.b);
		c*=.77+.34*g.g+.19*scale;
		shine=.46;
	} else if(kind==6) {
		if(id==6.) {
			glow=vec3(1.33,.532,.084)*(.93+.085*sin(TIME*3.+w.x));
		} else {
			c=id==33.?vec3(.93,.551,.129):vec3(.07,.502,.413);
			shine=.49;
		}
	} else {
		c*=.8+.26*g.r+.14*g.b;
		if(id==2. || id==3. || id==22.) c*=vec3(.82,.655,.623)*(.78+.46*g.a);
		if(w.z>60.4 && w.z<66.6 && w.y< -3.45 && abs(w.x)<6.59) {
			// A carved sandstone landing with a narrow border at the runner.
			float edge=abs(w.x);
			c=mix(c*vec3(.91,.691,.48),vec3(.718,.406,.224),g.r*.48);
			if(abs(edge-1.6)<.128 || abs(edge-5.3)<.13) c=mix(vec3(.054,.271,.293),vec3(.924,.535,.129),step(.71,fract(w.z*2.52)));
		}
	}
	vec3 h=normalize(VIEW+normalize(mat3(VIEW_MATRIX)*vec3(-.3,1.,.5)));
	ALBEDO=c*.746;
	EMISSION=c*vec3(.371,.348,.396)+glow+vec3(.087,.084,.114)+shine*pow(max(0.,dot(NORMAL,h)),31.);
	ROUGHNESS=.86-shine;
}
