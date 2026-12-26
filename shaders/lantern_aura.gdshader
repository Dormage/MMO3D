shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform bool flies = false;
varying float strength;

void vertex() {
    vec3 anchor = MODEL_MATRIX[3].xyz;
    float phase = dot(anchor.xz, vec2(5.31,9.73));
    float t = TIME*(.85+.22*sin(phase))+phase;
    strength = .78+.18*sin(t*1.8);
    if (flies) {
        anchor += vec3(1.05*sin(t)+.34*sin(2.7*t),.33*cos(1.7*t),.83*cos(.83*t));
        strength = .055+.945*pow(.5+.5*sin(t*2.35),2.);
    }
    // Screen-facing quads with world-space centres and normal depth testing.
    vec4 center = VIEW_MATRIX * vec4(anchor,1.);
    center.xy += VERTEX.xy * length(MODEL_MATRIX[0].xyz);
    POSITION = PROJECTION_MATRIX * center;
}

void fragment() {
    vec2 p = UV*2.-1.;
    float d = dot(p,p);
    float falloff = max(0.,1.-d);
    ALBEDO = COLOR.rgb;
    ALPHA = strength * falloff*falloff * (flies ? (.26*exp(-5.*d)+1.-smoothstep(.002,.021,d)) : .42*exp(-2.*d));
}
