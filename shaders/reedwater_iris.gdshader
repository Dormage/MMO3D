shader_type spatial;
render_mode cull_disabled,unshaded;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
varying vec2 eye;

void vertex() {
	vec3 p=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz-vec3(-13.33,8.93,-11.05);
	eye=vec2(p.x,dot(p,vec3(0.,-.45915,.88836)))/1.94;
}

void fragment() {
	float t=TIME;
	float blink=1.-smoothstep(.002,.035,abs(fract(t*.151)-.44));
	vec2 p=eye-vec2(.185*sin(.67*t)*cos(.44*t),.084*sin(.96*t));
	float r=length(p);
	float a=atan(p.y,p.x+.00001);
	float n=texture(grain,vec2(a*1.4324,r*.074+sin(t)*.011)).r;
	float ray=sin(a*79.+n*9.+r*2.)*.18+n*.77;
	float opening=.194+.033*sin(t*1.6);
	float pupil=abs(p.x)/opening+pow(abs(p.y)/.715,1.66);
	vec3 iris=mix(vec3(.021,.28,.266),vec3(.18,1.,.877),ray+.41*(1.-r));
	iris+=vec3(.47,.32,.045)*(1.-smoothstep(.07,.53,abs(pupil-1.)));
	vec3 col=mix(vec3(.016,.006,.051),iris,smoothstep(.954,1.1,pupil));
	col+=vec3(.79,.91,1.)*(1.-smoothstep(.083,.138,length(eye+vec2(.239,.328))));
	float eyelid=abs(eye.y)+eye.x*eye.x*.45;
	float lid=smoothstep(.881,.941,eyelid+blink*.937);
	ALBEDO=mix(col,vec3(.183,.017,.089),max(lid,smoothstep(.89,.99,length(eye))));
}
