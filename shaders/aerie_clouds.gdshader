shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled;
uniform sampler2D billows : repeat_enable, filter_linear_mipmap;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
varying vec2 p;

void vertex(){
	p=(MODEL_MATRIX*vec4(VERTEX,1.)).xz;
}

void fragment(){
	vec2 drift=vec2(.48,.18)*TIME;
	vec2 uv=(p-drift)*.009;
	vec2 mist=texture(vapor,uv*.55).rg;
	// Two cloud decks with view-dependent parallax and baked billow gradients.
	vec2 lower=uv*.63 + (p-CAMERA_POSITION_WORLD.xz)*.004 + drift*.003;
	vec3 base=texture(billows,lower).rgb;
	vec3 top=texture(billows,uv+mist*.099).rgb;
	float depth=base.r+.21*(base.b+base.g-1.);
	vec3 c=mix(vec3(.18,.36,.68),vec3(.67,.756,.94),smoothstep(.18,.98,depth));
	float sun=smoothstep(.35,1.1,top.r+.42*(top.g+top.b-1.));
	float mask=smoothstep(.55,.75,top.r*.68+.54*mist.x+.22*(mist.y-.5));
	vec3 cumulus=mix(vec3(.36,.574,.836),vec3(1.,.962,.893),sun);
	c=mix(c,cumulus,mask);
	ALBEDO=mix(c,vec3(.713,.842,.965),.08);
}
