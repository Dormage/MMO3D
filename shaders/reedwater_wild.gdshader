shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
uniform int kind;
uniform bool cutaway;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
#include "res://shaders/ossivar_blight.gdshaderinc"
varying vec3 w;
varying float court_screen;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	court_screen=0.;
	if(kind==2 && cutaway) {
		// In the Hollow Court keep the overhead ribs out of Ossivar's
		// damage warning. Preserve the far arch and the free-camera view.
		vec3 court=(VIEW_MATRIX*vec4(83.,4.,-57.,1.)).xyz;
		float depth=(VIEW_MATRIX*vec4(w,1.)).z;
		court_screen=(1.-smoothstep(8.5,13.,length(court.xy)))*smoothstep(-2.,.5,depth-court.z);
	}
	if(kind==0) {
		// The original reed bed intersects the narrow western approach.
		if (w.x> -27. && w.x< -13. && w.z> -1. && w.z<11.) {
			float offset=dot(w.xz-vec2(-14.33,.95),vec2(.616,.787));
			VERTEX.xz+=vec2(.616,.787)*sign(offset)*max(0.,2.04-abs(offset));
		}
		float sway=breeze(w.xz,TIME)+.43*sin(TIME*3.+w.z*1.4);
		VERTEX.xz+=sway*vec2(.094,.057)*smoothstep(.2,4.2,w.y);
	} else if(kind==1) {
		float open=smoothstep(2.94,5.9,length(w.xz-vec2(-13.33,-11.05)));
		VERTEX.y+=sin(TIME*1.15+w.x*.41+w.z*.26)*open*.205;
	}
}

void fragment() {
	vec3 up=VIEW_MATRIX[1].xyz;
	vec3 n=dot(NORMAL,up)<0. ? -NORMAL : NORMAL;
	NORMAL=normalize(mix(n,up,kind==0?.48:.23));
	vec3 p=pow(max(COLOR.rgb,vec3(0.)),vec3(.5));
	vec2 uv=(w.xz+vec2(.16,.7)*w.y)*.141;
	vec4 g=texture(grain,uv);
	vec3 light=vec3(0.);
	vec3 c=p*.65;
	if(kind==0 || kind==2) {
		float green=smoothstep(-.05,.13,p.g-p.r);
		float straw=smoothstep(.41,.88,p.g);
		vec3 leaf=mix(vec3(.066,.141,.201),vec3(.247,.369,.189),g.r);
		leaf=mix(leaf,vec3(.226,.474,.374),smoothstep(.104,.47,p.g));
		vec3 rust=mix(vec3(.153,.074,.157),vec3(.438,.151,.22),smoothstep(.13,.74,p.r));
		c=mix(rust,leaf,green);
		c=mix(c,vec3(.695,.462,.232),straw);
		c*=.77+g.r*.38+.17*g.a;
		if(kind==2) {
			// Leave the floor, altar and sockets intact under the follow camera.
			if(cutaway && w.y>4.) {
				vec2 d=(SCREEN_UV-.5)*vec2(1.37,1.);
				float fade=(1.-smoothstep(.19,.42,length(d)-.24*court_screen))*smoothstep(4.,6.,w.y);
				if(fract(dot(floor(FRAGCOORD.xy),vec2(.75488,.56984))) < fade) discard;
			}
			// Old bone, wet slate and turquoise skull lamps at the Hollow Court.
			if(p.r>.73 && p.g>.45 && p.b<.41) {
				c=vec3(.101,.139,.168);
				light=vec3(.108,.79,.78)*(.76+.18*sin(TIME*3.2+w.x))*(.61+g.r*.39);
			} else if(p.r>.4 && p.g>.3 && p.b>.24) {
				float high=smoothstep(3.,5.,w.y);
				vec3 ivory=mix(vec3(.211,.236,.245),vec3(.693,.562,.385),high);
				c=ivory*(.53+.67*g.r+.18*g.g);
				c*=.83+.17*smoothstep(.03,.24,g.b);
				if(w.y<3. && dot(n,up)>.72) {
					vec2 q=w.xz-vec2(83.,-57.);
					float radius=length(q);
					float marks=atan(q.y,q.x+.0001)*24.;
					float stamp=abs(radius-5.22);
					float edge=1.-smoothstep(.028,.075,abs(stamp-.383));
					float gem=1.-smoothstep(.27,.342,stamp+.42*(1.-cos(marks)));
					light=vec3(.05,.46,.442)*(edge+gem)*(.7+.24*sin(TIME*1.72+marks*.125));
				}
			} else if(p.r<.07) {
				c=vec3(.133,.11,.143);
			}
		}
	} else if(kind==1) {
		float red=smoothstep(.012,.19,p.r-p.g);
		c=mix(p*vec3(.54,.91,.86),vec3(.237,.034,.103)+p*vec3(.534,.18,.286),red);
		c*=.75+.41*g.r+.18*g.a;
		c*=.66+.39*max(0.,dot(n,up));
		float peak=smoothstep(3.,8.,w.y);
		float pulse=.5+.5*sin(length(w.xz-vec2(-13.33,-11.05))*2.4-TIME*1.83);
		light=vec3(.364,.024,.094)*red*peak*pulse*(1.-smoothstep(.01,.193,g.b));
	} else {
		float stain=1.-smoothstep(.2,2.4,w.y+.7*(g.r-.5));
		c=mix(vec3(.192,.157,.18),vec3(.53,.392,.28),p.r)*(.64+.44*g.r+.31*g.g);
		c=mix(c,vec3(.102,.242,.195),stain);
		if(p.r>.93 && p.g<.8) light=vec3(.98,.387,.072);
	}
	ALBEDO=c*.82;
	EMISSION=c*.193+vec3(.015,.026,.041)+light;
	ROUGHNESS=.84;
	if(kind==2 && w.y<3.12 && dot(n,up)>.61) {
		poison(w.xz,ALBEDO,EMISSION,ROUGHNESS);
	}
}
