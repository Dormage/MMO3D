shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never;
void fragment() {
    vec2 p = UV*2.-1.;
    float r = length(p);
    float a = atan(p.y,p.x+.00001);
    float outer = pow(.5+.5*cos(3.*a-2.6*TIME),4.);
    float inner = pow(.5+.5*cos(2.*a+2.*TIME),6.);
    float rune = exp(-45.*abs(r-.67))*step(.15,cos(24.*a-4.*TIME));
    ALBEDO = mix(vec3(.1,.94,1.),vec3(.76,.46,1.),outer);
    ALPHA = (outer*exp(-16.*abs(r-.75)) + inner*exp(-18.*abs(r-.59)) + .7*rune)
        * (1.-smoothstep(.85,1.,r));
}
