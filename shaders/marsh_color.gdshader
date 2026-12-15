shader_type spatial;
render_mode cull_disabled,specular_disabled;
uniform sampler2D detail : source_color,filter_linear_mipmap,repeat_enable;
uniform bool leaves;
uniform bool wood;
varying vec3 w;
void vertex(){
	w=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;
	if(leaves){
		float t=TIME*1.5+w.x*0.42+w.z*0.54;
		VERTEX.x+=0.069*sin(t)*smoothstep(0.0,3.8,w.y);
	}
}
void fragment(){
	if(!FRONT_FACING) NORMAL=-NORMAL;
	vec3 paint=pow(max(COLOR.rgb,vec3(0.0)),vec3(0.48));
	if(leaves){
		float green=step(paint.r,paint.g);
		paint=mix(paint*vec3(1.05,0.87,0.85),paint*vec3(0.92,1.03,0.91)+vec3(0.077,0.066,0.044),green);
	}
	if(wood){
		float grain=texture(detail,w.xz*vec2(0.28,1.6)+w.y*0.18).r;
		float pale=smoothstep(0.39,0.73,paint.g);
		vec3 bark=mix(vec3(0.27,0.155,0.115),vec3(0.57,0.365,0.215),smoothstep(0.03,0.48,paint.r));
		paint=mix(bark,vec3(0.75,0.64,0.45),pale)*(0.74+0.53*grain);
	}
	ALBEDO=mix(paint,vec3(dot(paint,vec3(0.27,0.57,0.16))),0.18);
	EMISSION=paint*0.18;
}
