vec4 item_frame(vec4 rim_color, vec2 uv, vec3 tint_rgb, int slot_state, bool accent) {
	vec2 p=abs(uv-.5)*2.;
	float rim=smoothstep(.64,.82,max(p.x,p.y));
	float t=TIME;
	float pulse=.5+.5*sin(t*2.1);
	vec3 gold=vec3(1.,.72,.29);
	if(slot_state==0) {
		rim_color.rgb*=vec3(.72,.58,.47)+rim*(.09*pulse);
	} else if(slot_state==1) {
		rim_color.rgb*=.66+.36*rim;
		rim_color.rgb+=tint_rgb*(1.-length(p)*.68)*(.11+.12*pulse);
	} else {
		rim_color.rgb=vec3(dot(rim_color.rgb,vec3(.3,.6,.1)))*vec3(.64,.55,.49);
	}
	if(accent) {
		float sweep=1.-smoothstep(.0,.11,abs((uv.x+uv.y)*.5-fract(t*.56)));
		rim_color.rgb+=gold*rim*(.26+.54*sweep)+.047;
	}
	return rim_color;
}
