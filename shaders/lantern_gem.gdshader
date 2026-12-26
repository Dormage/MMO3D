shader_type spatial;
render_mode cull_disabled;
uniform bool amber = false;
varying vec3 world;

void vertex() {
    world = (MODEL_MATRIX * vec4(VERTEX,1.)).xyz;
    if (amber) {
        world.y += .14 + .09*sin(TIME*1.7 + world.x*.4);
        VERTEX.y = world.y;
    }
}

void fragment() {
    vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL,0.)).xyz);
    float face = .5 + .5*dot(n,normalize(vec3(.8,.3,-.6)));
    float rim = pow(1.-clamp(abs(dot(NORMAL,VIEW)),0.,1.),2.);
    float t = TIME*1.7 + dot(world.xz,vec2(.4,.13));
    float sweep = pow(.5+.5*cos(world.y*4. + world.x*.9 - t),9.);
    float glint = pow(.5+.5*cos(17.*face+t),15.);
    vec3 light = amber ? vec3(1.,.43,.055) : mix(COLOR.rgb,vec3(.11,.6,1.),.24);
    vec3 base = amber ? vec3(.33,.041,.002) : vec3(.024,.014,.15);
    ALBEDO = base + light*.16;
    EMISSION = base + light*(.09+face*face*.88+rim*.82+.32*sweep+.12*sin(t))
        + mix(light,vec3(1.),.55)*(.42*glint+.75*rim*sweep);
    ROUGHNESS = .18;
}
