shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_add;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform bool corona = false;
varying float strength;
varying float phase;

void vertex() {
	vec3 pos=MODEL_MATRIX[3].xyz;
	phase=pos.x*1.7+pos.z;
	float t=fract(TIME*.105+phase);
	strength=1.-smoothstep(27.,55.,distance(pos,CAMERA_POSITION_WORLD));
	if (corona) {
		pos.y+=sin(TIME*1.3)*.14;
	} else {
		strength*=sin(t*3.141593);
		pos.xz+=vec2(t*13.-6.5,t*4.-2.);
		pos.y+=.23*sin(TIME*1.62+phase);
	}
	vec4 center=VIEW_MATRIX*vec4(pos,1.);
	center.xy+=VERTEX.xy*step(.001,strength);
	POSITION=PROJECTION_MATRIX*center;
}

void fragment() {
	vec2 q=UV-.5;
	float falloff=max(0.,1.-4.*dot(q,q));
	if (corona) {
		float v=texture(grain,q*1.3+vec2(.02,-.17)*TIME).r;
		ALBEDO=vec3(1.,.236,.025);
		ALPHA=strength*falloff*falloff*falloff*(.44+v*.78);
	} else {
		float v=texture(grain,UV*vec2(.47,.29)+vec2(phase-TIME*.074,.04*TIME)).r;
		ALBEDO=vec3(.95,.49,.204);
		ALPHA=.205*strength*falloff*falloff*smoothstep(.2,.82,v);
	}
}
