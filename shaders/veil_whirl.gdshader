shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
// Light left behind by four spinning tentacle tips. The disc is one unit wide
// at the tips, so the script only has to place it on the real joints.
uniform vec3 tone : source_color;
uniform vec3 edge : source_color;
uniform float lead;  // angle of one tip around +Y
uniform float heat;
varying vec2 at;

void vertex() {
	at = VERTEX.xz;
	// Dip towards the hub like the arms themselves.
	VERTEX.y -= .16*(1.0-min(1.0,dot(at,at)));
}

void fragment() {
	float r = length(at);
	float behind = mod(lead-atan(at.x,at.y),1.570796);
	float fade = exp(-1.25*behind)*smoothstep(1.570796,1.2,behind);
	// The streak drifts outwards and frays into finer threads as it cools.
	float path = 1.0+.10*behind;
	float width = .045+.045*behind;
	float line = exp(-pow((r-path)/width,2.0));
	float thread = exp(-pow((r-path+.085+.05*behind)/.026,2.0))+.7*exp(-pow((r-path+.2+.02*behind)/.020,2.0));
	float veil = smoothstep(.18,.95,r)*(1.0-smoothstep(path-.02,path+.02,r))*exp(-3.4*behind);
	float hot = exp(-9.0*behind);
	ALBEDO = tone*(2.1*line+1.3*thread+.75*veil)+edge*(line*hot*2.8+.5*thread*hot);
	ALPHA = heat*fade*(line+.75*thread+veil)*(1.0-smoothstep(1.12,1.2,r));
}
