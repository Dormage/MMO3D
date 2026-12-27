shader_type spatial;
render_mode cull_disabled, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
uniform sampler2D atlas : source_color, filter_linear_mipmap, repeat_enable;
uniform vec4 tint : source_color;
uniform bool painted;
varying vec3 world;
void vertex(){
	world = (MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;
	// Keep the pattern in rest coordinates and leave rugs fixed on the floor.
	float billow = .056*breeze(world.xz,TIME) + .022*sin(world.z*3.1+world.x*1.7-TIME*3.6);
	VERTEX.y += billow*smoothstep(1.35,2.9,world.y);
}
void fragment(){
	if (!FRONT_FACING) NORMAL=-NORMAL;
	vec3 cloth=texture(atlas,UV).rgb*tint.rgb*(painted?COLOR.rgb:vec3(1.0));
	vec3 n=abs(mat3(INV_VIEW_MATRIX)*NORMAL);
	vec2 p=n.y>0.6?world.xz:vec2(n.x>n.z?world.z:world.x,world.y);
	// Interlocking woven diamonds, with a second thread around each centre.
	vec2 tile=p*vec2(0.86,0.73);
	vec2 a=abs(fract(tile)-0.5);
	float d=a.x+a.y;
	float aa=clamp(fwidth(d),0.008,0.09);
	float ink=1.0-smoothstep(.019,.019+aa,abs(d-.5));
	float gold=1.0-smoothstep(.012,.012+aa,min(abs(d-.34),abs(d-.66)));
	gold=max(gold,1.0-smoothstep(.06,.09,min(d,1.0-d)));
	vec3 dye=mix(cloth,cloth*cloth,0.11)*(1.0-0.18*ink);
	dye=mix(dye,vec3(.96,.57,.17),gold*.67*(1.0-smoothstep(.045,.09,aa)));
	ALBEDO=dye;
	EMISSION=cloth*0.17;
	BACKLIGHT=dye*.16;
	ROUGHNESS=.82;
}
