shader_type spatial;
render_mode cull_disabled;
uniform vec4 tint : source_color;
uniform vec4 radiance;
uniform float metal;
uniform int finish;
varying vec3 local;
varying float offset;
void vertex(){
	local = VERTEX;
	offset = dot(MODEL_MATRIX[3].xz,vec2(.31,.53));
}
void fragment(){
	if(!FRONT_FACING) NORMAL = -NORMAL;
	float t = TIME + offset;
	float rim = pow(1.-clamp(dot(NORMAL,VIEW),0.,1.),3.);
	ALBEDO = tint.rgb;
	METALLIC = metal;
	ROUGHNESS = .32;
	if(finish==0){
		float band = fract(dot(local,vec3(.18,.32,.11))-t*.33);
		float shine = exp(-48.*abs(band-.5));
		ROUGHNESS = .18;
		EMISSION = radiance.rgb*(.85+.22*rim)+tint.rgb*rim*.53+mix(tint.rgb,vec3(1.),.48)*shine*1.4;
	}else if(finish==1){
		float flicker = sin(t*4.-local.y*6.)+.43*sin(t*9.+local.x*8.);
		EMISSION = radiance.rgb*(.91+.24*flicker);
	}else{
		EMISSION = radiance.rgb*(.82+.24*sin(t*2.7-local.y*3.)+.39*rim);
	}
}
