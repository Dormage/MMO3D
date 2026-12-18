shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
uniform float charge;
uniform float age = -1.;
uniform bool tempest;

// Keep thin inlaid lines readable when the arena is foreshortened.
float stroke(float dist, float width, float aa) {
	return 1.-smoothstep(width,width+aa,abs(dist));
}
void fragment() {
	vec2 p=UV*2.-1.;
	float d=length(p);
	float a=atan(p.y,p.x+.00001);
	float aa=max(.002,fwidth(d));
	float sector=tempest?9.:6.;
	float n=sector*a;
	float t=age<0.?charge:1.+age;
	float spoke=abs(fract(n/TAU+.5)-.5)*TAU/sector;
	float jewel=abs(d-.79)+spoke*.69;
	float mark=stroke(jewel-.082,.009,aa)+stroke(jewel,.025,aa);
	float curl=sin(n+10.*(d-.79)+sin(11.*d-6.*t)*.62);
	float flow=abs(curl+.24*sin(4.*n+55.*d-t*11.));
	float stream=exp(-14.*flow)*smoothstep(.13,.41,d)*(1.-smoothstep(.7,.82,d));
	float rim=stroke(d-.988,.009,aa);
	float trim=stroke(d-.91,.003,aa)*smoothstep(-.7,.1,cos(n*3.));
	float ticks=stroke(d-.934,.021,aa)*smoothstep(.89,.99,cos(n*8.));
	float front=age<0.?1.-charge:1.-pow(max(0.,1.-age*2.35),2.);
	float wave=exp(-37.*abs(d-front));
	float light=age<0.?.0:exp(-7.*age);
	float cracks=abs(sin(spoke*sector*.5+.26*sin(52.*d+n)+.14*sin(113.*d-n)));
	float fracture=exp(-14.*cracks)*smoothstep(.08,.26,d);
	float haze=exp(-9.*abs(d-.94))+.34*(1.-d)*(.8+.41*curl);
	vec3 gold=vec3(1.,.69,.2);
	vec3 ice=vec3(.19,.98,1.25);
	vec3 royal=vec3(.02,.23,.94);
	float line=rim+trim+wave*(.51+light)+stream*(.38+.51*charge)+fracture*light*2.;
	vec3 color=vec3(.009,.025,.13)+royal*(haze*.63+light*.61)+ice*line+gold*(mark+ticks);
	float fade=age<0.?1.:1.-smoothstep(.055,.62,age);
	ALBEDO=color;
	ALPHA=min(1.,.26+haze*.37+line+mark+ticks+light*.48)*fade*(1.-smoothstep(.993,1.,d));
}
