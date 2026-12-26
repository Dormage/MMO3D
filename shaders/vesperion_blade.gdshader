shader_type spatial;
render_mode unshaded, cull_disabled;
varying vec4 hue;
varying float height;
void vertex() {
	hue = INSTANCE_CUSTOM;
	height = VERTEX.y;
}
void fragment() {
	float flare = pow(max(0.,cos(height*3.1-hue.a*18.)),8.);
	float facet = .5+.5*dot(normalize(NORMAL),normalize(vec3(.48,.73,.6)));
	vec3 crystal = hue.rgb*(.43+.75*facet+.84*flare) + vec3(.29)*pow(facet,4.);
	vec3 edge = hue.rgb*1.52+vec3(.64);
	ALBEDO = UV.x<.5 ? COLOR.rgb*(.43+.94*facet) : (UV.x>1.5 ? edge : crystal);
}
