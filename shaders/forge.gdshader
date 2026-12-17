shader_type spatial;
render_mode unshaded;
varying vec3 local;
void vertex() { local = VERTEX; }

void fragment() {
	float t = TIME * 3.8;
	float h = local.y;
	float x = local.x + 0.045*sin(t + h*7.0) + 0.032*sin(h*13.0 - t*1.6);
	float crest = sin(x*23.0 + t) + 0.55*sin(x*39.0 - t*1.7 + h*4.0);
	float turbulence = sin(x*33.0 + sin(t*1.3) - h*14.0 + t*2.7);
	float heat = clamp(1.45 - h*1.3 + crest*0.17 + turbulence*0.12 - abs(x)*0.46, 0.0, 1.0);
	ALBEDO = mix(vec3(0.06,0.004,0.002),vec3(1.55,0.14,0.01),smoothstep(0.02,0.48,heat))
		+ vec3(1.0,0.76,0.18)*smoothstep(0.48,1.0,heat);
}
