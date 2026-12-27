shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
uniform sampler2D grain : filter_linear_mipmap, repeat_enable;
uniform bool cutaway;
uniform bool simple;
uniform int kind; // 0 stone, 1 canopy, 2 undergrowth, 3 lily, 4 reed
varying vec3 w;
varying float tint;
varying float crown;

void vertex() {
	w = (MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	vec3 root = MODEL_MATRIX[3].xyz;
	tint = fract(dot(root.xz,vec2(.3184,.7527)));
	crown = smoothstep(.25,.97,VERTEX.y);
	if (kind!=0) {
		float push = .85*breeze(w.xz,TIME)+.31*sin(TIME*3.15+w.z*2.6+w.y*2.);
		float sway = kind==1 ? .113*crown : .083*smoothstep(.02,.52,VERTEX.y);
		if (kind==3) {
			VERTEX.y += .011*push;
		} else {
			// Instances have random yaw. Bend them along the same world direction.
			vec3 downwind = transpose(mat3(MODEL_MATRIX))*vec3(1.,0.,.46);
			VERTEX += normalize(downwind)*push*sway/max(.48,length(MODEL_MATRIX[0].xyz));
		}
	}
}

void fragment() {
	if (kind==1 && cutaway && crown>.04 && PROJECTION_MATRIX[3].w==0.) {
		float gap = smoothstep(.68,1.64,length(VERTEX.xy));
		if (gap<fract(dot(FRAGCOORD.xy,vec2(.75487766,.56984029)))) discard;
	}
	if (!FRONT_FACING) NORMAL=-NORMAL;
	vec3 c = COLOR.rgb;
	vec3 fill = vec3(.0);
	if (kind==0) {
		vec3 n = mat3(INV_VIEW_MATRIX)*NORMAL;
		vec2 p = abs(n.y)>.58 ? w.xz : vec2(abs(n.z)>.65?w.x:w.z,w.y);
		vec4 g = texture(grain,p*vec2(.158,.24));
		c *= .52+.255*g.g+.17*g.a;
		float moss = smoothstep(.48,.81,g.r+.22*n.y-.051*tint);
		c = mix(c,c*vec3(.71,.95,.56),moss);
		fill = c*vec3(.086,.116,.176);
	} else {
		float rim = 1.-abs(dot(NORMAL,VIEW));
		float dapple = simple ? .5 : texture(grain,(w.xz+w.y*.59)*.51).r;
		c *= mix(vec3(.84,.9,1.05),vec3(1.09,1.,.81),tint)*(.78+.36*dapple);
		if (kind==1) {
			c *= .57+.23*crown;
			// Give each spray the broad normal of its sun-facing crown.
			vec3 up = mat3(VIEW_MATRIX)*vec3(0.,1.,0.);
			NORMAL = normalize(NORMAL+.67*up);
			fill = c*(.14+.086*crown+.095*rim*rim);
		} else {
			c *= .78;
			fill = c*.175;
		}
	}
	ALBEDO = c;
	EMISSION = fill;
	ROUGHNESS = .87;
}
