shader_type canvas_item;
render_mode unshaded;
uniform int state; // free, occupied, locked
uniform float offset;
uniform bool selected;
uniform bool hovered;
uniform vec4 tint : source_color;
void fragment() {
	vec4 frame=texture(TEXTURE,UV);
	vec2 p=abs(UV-.5)*2.;
	float rim=smoothstep(.64,.82,max(p.x,p.y));
	float t=TIME+offset;
	float pulse=.5+.5*sin(t*2.1);
	vec3 gold=vec3(1.,.72,.29);
	if(state==0) {
		frame.rgb*=vec3(.72,.58,.47)+rim*(.09*pulse);
	} else if(state==1) {
		frame.rgb*=.66+.36*rim;
		frame.rgb+=tint.rgb*(1.-length(p)*.68)*(.11+.12*pulse);
	} else {
		frame.rgb=vec3(dot(frame.rgb,vec3(.3,.6,.1)))*vec3(.64,.55,.49);
	}
	if(hovered || selected) {
		float sweep=1.-smoothstep(.0,.11,abs((UV.x+UV.y)*.5-fract(t*.56)));
		frame.rgb+=gold*rim*(.26+.54*sweep)+.047;
	}
	COLOR=frame;
}
