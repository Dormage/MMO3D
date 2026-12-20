shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform int kind;
uniform sampler2D grain : filter_linear_mipmap,repeat_enable;
varying vec3 p;

void vertex() {
	p=VERTEX;
	if (kind==1) {
		if (p.x < -92.3 && p.x > -93.7 && p.z > -6.7 && p.z < -5.3) {
			VERTEX.y += .095*sin(TIME*9.+p.x*16.)+.048*sin(TIME*14.+p.z*24.);
		}
	} else if (kind==2) {
		VERTEX.z += .09*sin(TIME*3.+p.x*2.+4.*p.y);
		VERTEX.y += .03*sin(TIME*4.+p.x*2.);
	} else if (kind==3) {
		// Shared phase across all vertices in a bee, including its wings.
		float phase=UV.x*6.28;
		float t=TIME*(1.+UV.x)+phase;
		VERTEX += vec3(.54*sin(t), .24*sin(t*1.9)+.038*sin(TIME*14.+phase), .69*cos(t));
	}
}
void fragment() {
	if (!FRONT_FACING) NORMAL=-NORMAL;
	vec3 c=COLOR.rgb;
	if (kind==1) {
		EMISSION = c * vec3(1.,.51,.18) * (.93+.19*sin(TIME*7.+p.x)+.13*sin(TIME*14.+p.z));
		c *= .39;
	} else if(kind==0) {
		vec4 g=texture(grain,p.xz*.52+p.y*vec2(.31,.43));
		c *= .59+.34*g.a;
	}
	ALBEDO=c;
}
