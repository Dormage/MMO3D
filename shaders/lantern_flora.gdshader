shader_type spatial;
render_mode cull_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
uniform float glow;
uniform bool fern;
varying float pulse;
void vertex() {
    vec3 w = (MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
    pulse = .76+.24*sin(TIME*1.85+dot(w.xz,vec2(.75,.39))+w.y);
    if(fern) VERTEX.xz += .07*w.y*vec2(breeze(w.xz,TIME),.45*cos(w.x+TIME*.9));
}
void fragment() {
    ALBEDO = COLOR.rgb*.86;
    EMISSION = COLOR.rgb*glow*pulse*(.44+pow(1.-abs(dot(NORMAL,VIEW)),1.6));
    ROUGHNESS = .49;
}
