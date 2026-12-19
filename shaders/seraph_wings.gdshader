shader_type spatial;
render_mode cull_disabled;
// Day UVs follow each shaft. Night UVs form a continuous chart over the fan.
uniform bool day;
uniform bool eclipse;
uniform vec2 pulse = vec2(0.0);

void fragment(){
	if (!FRONT_FACING) NORMAL=-NORMAL;
	float t=UV.x;
	float rim=pow(1.-clamp(dot(NORMAL,VIEW),0.,1.),2.);
	float wave=exp(-abs(t-.04-1.42*pulse.x)*10.)*pulse.y;
	vec3 solar=eclipse ? vec3(1.,.11,.16) : vec3(1.,.52,.07);
	vec3 lunar=eclipse ? vec3(.67,.14,1.) : vec3(.29,.34,1.);
	if(day){
		float vane=abs(UV.y*2.-1.);
		float bars=.5+.5*sin(119.*(t-.095*vane));
		float metal=smoothstep(.78,.82,t+.045*vane);
		vec3 ivory=mix(vec3(.78,.47,.29),vec3(1.,.976,.92),.88-.36*vane+.10*bars);
		ALBEDO=mix(ivory,vec3(1.,.51,.115),metal);
		ROUGHNESS=.42-metal*.21;
		METALLIC=.14+.56*metal;
		float line=exp(-85.*abs(t+.045*vane-.72));
		EMISSION=solar*(.15*metal+.51*line+.32*rim+pulse.y*.33+wave*1.35)+ivory*.11;
	}else{
		float rib=abs(fract(UV.y*10.)-.5)*2.;
		float trim=exp(-abs(t-.88-.045*rib*rib)*95.);
		float silk=.5+.5*cos(t*23.+UV.y*43.-TIME*.72);
		vec2 chart=UV*vec2(19.,37.);
		vec2 cell=floor(chart);
		float star=fract(sin(dot(cell,vec2(17.91,31.17)))*3256.43);
		vec2 q=fract(chart)-.5;
		float dust=smoothstep(.78,.94,star)*exp(-80.*dot(q,q))*(.62+.38*sin(TIME*2.+cell.y));
		ALBEDO=mix(vec3(.024,.009,.071),vec3(.29,.036,.38),t*t*(1.-rib*.62));
		ROUGHNESS=.37;
		METALLIC=.22;
		EMISSION=lunar*(.09*silk+.29*rim+.27*rib*rib+.61*trim+pulse.y*.33+wave*1.8)
			+vec3(1.7,1.3,2.)*dust;
	}
}
