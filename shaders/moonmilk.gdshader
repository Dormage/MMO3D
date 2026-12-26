shader_type spatial;
render_mode unshaded, cull_disabled;
uniform sampler2D veins : filter_linear, repeat_disable;
varying vec2 world;
void vertex() {
    world = (MODEL_MATRIX*vec4(VERTEX,1.)).xz;
}
void fragment() {
    float t = TIME*.62;
    vec2 p = world*2.7;
    for (int i=1;i<=4;i++) {
        float k=float(i);
        p += .59*vec2(sin(p.y*k*.52+t),cos(p.x*k*.56-t));
    }
    float light = pow(1.-abs(sin(p.x+p.y)),5.);
    float edge = texture(veins,world/256.+.5).b;
    float foam = 1.-smoothstep(.48,.55,edge+.035*sin(p.x*3.+t*4.));
    vec3 water = mix(vec3(.02,1.05,.72),vec3(.009,.17,.265),smoothstep(.37,1.,edge));
    ALBEDO = water + vec3(.16,.82,.77)*(light*.44+foam*.93+.09*sin(p.y));
}
