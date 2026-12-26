shader_type spatial;
render_mode cull_disabled;
uniform sampler2D veins : filter_linear, repeat_disable;
varying vec2 world;

void vertex() {
    world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
}

vec2 hash(vec2 p) {
    vec3 v = fract(p.xyx * vec3(.1031,.1030,.0973));
    v += dot(v,v.yzx + 33.33);
    return fract((v.xx + v.yz)*v.zy);
}

float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = smoothstep(vec2(0.),vec2(1.),fract(p));
    return mix(mix(hash(i).x,hash(i+vec2(1,0)).x,f.x),
               mix(hash(i+vec2(0,1)).x,hash(i+1.).x,f.x),f.y);
}

// Distances to two neighbouring basalt plates and a per-plate tint.
vec3 plates(vec2 p) {
    vec2 g = floor(p);
    vec3 best = vec3(9.);
    for(int i=-1;i<=1;i++) {
        for(int j=-1;j<=1;j++) {
            vec2 k = g + vec2(float(i),float(j));
            vec2 h = hash(k);
            float d = length(k+.17+.66*h-p);
            if (d<best.x) { best=vec3(d,best.x,h.x); }
            else {best.y=min(best.y,d);}
        }
    }
    return best;
}

void fragment() {
    float grain = noise(world*14.)*.28 + noise(world*5.)*.32 + noise(world*1.6)*.4;
    vec3 field = texture(veins,world/256.+.5).rgb;
    float trail = smoothstep(.16,.88,field.g+grain*.42-.23);
    vec3 p = plates(world*vec2(.73,.88) + grain*.14);
    float gap = p.y-p.x;
    float moss = smoothstep(.55,.78,noise(world*.48)*.62+grain*.5+.32*(1.-field.r));
    vec3 stone = mix(vec3(.073,.063,.112),vec3(.195,.17,.24),p.z);
    stone = mix(stone,vec3(.036,.16,.135),moss);
    stone = mix(stone,vec3(.34,.225,.168),trail*.82);
    // Slowly drifting pools of shadow between the lit trails.
    float haze = noise(world*.095 + TIME*vec2(.042,-.03));
    stone *= mix(vec3(.43,.56,.81),vec3(.85,.89,1.),haze+trail*.22);
    ALBEDO = stone * (.5+grain) * (.28+.72*field.r) *
        mix(.37,.95+.14*exp(-gap*9.),smoothstep(.0,.049,gap));
    ROUGHNESS = .87-.54*field.b;
    // A brass compass inlaid into the crossing, pointing to both roads.
    float radius = length(world);
    float rose = abs(fract(atan(world.y,world.x)*1.27324+.5)-.5);
    float brass = 1.-smoothstep(.017,.048,min(abs(radius-3.1),abs(radius-3.32)));
    brass += step(1.15,radius)*(1.-smoothstep(2.85,2.95,radius+4.*rose));
    ALBEDO = mix(ALBEDO,vec3(.62,.32,.11),min(1.,brass));
    EMISSION = vec3(.013,.024,.051)*haze*haze + ALBEDO*.09 + brass*vec3(.24,.09,.015) + vec3(.01,.29,.26)*field.b*(.9+.16*sin(TIME*1.7+world.x));
}
