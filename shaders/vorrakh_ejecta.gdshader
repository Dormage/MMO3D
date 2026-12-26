shader_type spatial;
render_mode cull_disabled, unshaded, shadows_disabled;
uniform float age;
uniform bool nova;
varying flat float heat;
varying vec3 rock;

void vertex() {
	float s=INSTANCE_CUSTOM.y;
	float a=INSTANCE_CUSTOM.z;
	float k=INSTANCE_CUSTOM.w;
	float t=max(age,0.);
	float h=nova?smoothstep(-.86,-.18,age):0.;
	float radius=s*(.74-.115*k)*(1.-smoothstep(.61,1.28,t));
	float lift=h*s*(1.67+.78*sin(a)+.43*k);
	vec3 offset=vec3(.29*sin(a),lift-.21,.47*cos(a));
	// Pull the stones inward, then throw them back out along ballistic arcs.
	offset.x+=s*(-h*(1.4+.68*cos(a))+t*(6.47+2.56*sin(7.*a)));
	offset.y+=t*s*(7.7+3.46*cos(2.*a)+k)-10.6*t*t;
	offset.z+=h*.8*sin(a+age*3.)+t*cos(a)*1.5;
	rock=VERTEX;
	float roll=age*(4.+k)+a;
	VERTEX.xy=mat2(vec2(cos(roll),sin(roll)),vec2(-sin(roll),cos(roll)))*VERTEX.xy;
	VERTEX=VERTEX*radius+offset;
	heat=(.72*smoothstep(-.75,-.18,age)+.28*smoothstep(-.14,.0,age))*(1.-smoothstep(.21,1.,t));
}
void fragment() {
	vec3 n=normalize(cross(dFdx(VERTEX),dFdy(VERTEX)));
	float face=.4+.53*abs(n.y);
	float crack=1.-smoothstep(.04,.12,abs(rock.y+.18*sin(rock.x*9.)));
	ALBEDO=vec3(.22,.12,.17)*face+vec3(1.7,.34,.022)*heat*(.26+crack*1.72+.6*(1.-abs(n.z)));
}
