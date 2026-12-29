shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never;
uniform bool flight = false;
uniform float flight_time = 0.;
void fragment() {
    float t = flight ? flight_time : TIME;
    vec2 p = UV*2.-1.;
    float r = length(p);
    float a = atan(p.y,p.x+.00001);
    float outer = pow(.5+.5*cos(3.*a-2.6*t),4.);
    float inner = pow(.5+.5*cos(2.*a+2.*t),6.);
    float rune = exp(-45.*abs(r-.67))*step(.15,cos(24.*a-4.*t));
    ALBEDO = mix(vec3(.1,.94,1.),vec3(.76,.46,1.),outer);
    ALPHA = (outer*exp(-16.*abs(r-.75)) + inner*exp(-18.*abs(r-.59)) + .7*rune)
        * (1.-smoothstep(.85,1.,r));
    if (flight) {
        // Leave the inner radius clear for the player's selection marker.
        float aa = max(fwidth(r),.004);
        float rail = min(abs(r-.75),abs(r-.59));
        float lines = 1.-smoothstep(.007,.007+aa,rail);
        float gems = abs(fract(a*4./PI+.5)-.5)*.49 + abs(r-.67);
        float accents = 1.-smoothstep(.044,.044+aa,gems);
        float light = .64+.36*sin(t*2.45);
        ALBEDO = mix(vec3(.48,.16,1.),vec3(.93,.65,1.),outer);
        ALBEDO = mix(ALBEDO,vec3(1.,.62,.21),accents);
        ALPHA = max(accents, max(lines*.68, ALPHA*(.65+.35*light)));
    }
}
