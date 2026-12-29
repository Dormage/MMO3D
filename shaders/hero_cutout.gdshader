shader_type canvas_item;
render_mode unshaded;
// Let the hero's picture melt into the stage instead of ending at an edge.
uniform float foot = .07;

void fragment() {
	vec4 hero = texture(TEXTURE,UV);
	float side = smoothstep(0.,.05,UV.x)*smoothstep(0.,.05,1.-UV.x);
	COLOR = vec4(hero.rgb,hero.a*side*smoothstep(0.,foot,1.-UV.y));
}
