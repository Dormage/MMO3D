shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
#include "res://shaders/ambient_wind.gdshaderinc"
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
#include "res://shaders/aerie_garden.gdshaderinc"
uniform int layer = 0;
uniform vec3 statue_base;
uniform vec3 statue_right;
uniform vec3 head_shift;
uniform float wing_lift;
uniform sampler2D vapor : repeat_enable, filter_linear_mipmap;
varying vec3 world;

// The five 3.52 m ruin foundations share RootSoil batches with tree and rock
// footprints. Match their perimeter vertices using tools/sky_archipelago.py's
// original map coordinates, so the paving ends exactly at the mesh edge.
const vec2 RUINS[5] = {vec2(443.,375.),vec2(32.,68.),vec2(658.,42.),vec2(183.,640.),vec2(625.,686.)};

void vertex(){
	world = (MODEL_MATRIX * vec4(VERTEX,1.)).xyz;
	if(layer==14){
		UV=vec2(0.);
		for(int i=0;i<5;i++){
			vec2 local=world.xz-(RUINS[i]-370.)/2.96;
			if(abs(dot(local,local)-3.52*3.52)<.08) UV=local;
		}
		// Soil has no UVs. Flag the whole face, including its centre.
		COLOR.a=step(1.,dot(UV,UV));
	}
	if(layer==10){
		vec3 rel=world-statue_base;
		float wings=smoothstep(1.7,7.8,abs(dot(rel,statue_right)))*smoothstep(1.,3.,rel.y);
		VERTEX+=head_shift*smoothstep(3.1,6.45,rel.y)*(1.-wings);
		VERTEX.y+=wing_lift*wings;
	}
	if(layer==9){
		float phase=TIME*4.3+(world.x+world.z)*1.6;
		VERTEX.y += .68*sin(phase)+.16*sin(phase*2.);
		VERTEX.x += .165*sin(world.z+TIME*2.7);
	}
	if(layer==1){
		if(on_paving(world)) VERTEX.y-=1.;
		float wind=breeze(world.xz,TIME);
		float bend=smoothstep(.04,.45,fract(world.y+.03));
		VERTEX.x += .088*wind*bend;
		VERTEX.z += .036*sin(TIME*2.2+world.z)*bend;
	}
	if(layer==5) VERTEX.y += .18+.052*sin(world.z*4.2+world.x*4.5+TIME*4.3);
}
void fragment(){
	vec3 c=pow(max(COLOR.rgb,vec3(.001)),vec3(.55));
	vec2 p=world.xz;
	float facing=clamp(dot(NORMAL,VIEW),0.,1.);
	float fresnel=pow(1.-facing,3.);
	if(layer==1){
		vec2 leaves=texture(grain,(p+world.y*vec2(.23,.36))*.165).ra;
		float sunward=smoothstep(.2,.8,leaves.y);
		c=mix(c*vec3(.76,.94,.87),vec3(.65,.84,.32),.25*sunward);
		c*=.59+.25*leaves.x+.39*leaves.y;
		EMISSION=c*(.13+.08*facing);
	}
	if(layer==7){
		float bark=texture(grain,vec2(p.x+p.y,world.y*.31)*.28).g;
		c=mix(c,vec3(.45,.24,.135),.34)*(.59+bark*.76);
	}
	if(layer==8 || layer==10 || layer==12 || layer==13){
		vec2 uv=(p+world.y*vec2(.31,.53))*.147;
		float grainy=texture(grain,uv).g;
		float patina=texture(vapor,uv*.68).r;
		if(layer==12){
			c=mix(vec3(.47,.52,.62),vec3(.69,.73,.77),c.g);
			c=mix(c,vec3(.34,.581,.361),smoothstep(.548,.737,patina)*facing);
		}else if(layer==13){
			c=mix(c,vec3(.37,.505,.72),.68*(1.-smoothstep(-16.,-.3,world.y)));
		}else{
			c=mix(c,vec3(.77,.675,.518),.22);
			c=mix(c,vec3(.145,.466,.422),.42*smoothstep(.56,.74,patina));
			EMISSION=vec3(.045,.127,.165)*fresnel;
		}
		c*=.61+.72*grainy;
		if(layer==10){
			// A copper wing filigree. Follow the resting surface so the engraving
			// stays registered during the lift, gathering light on each inhale.
			vec3 rel=world-statue_base;
			float span=abs(dot(rel,statue_right));
			float wing=smoothstep(1.75,2.52,span)*smoothstep(1.7,2.8,rel.y);
			float arch=length(vec2(span-2.4,rel.y-5.86));
			float arc=abs(fract(.69*arch)-.5);
			float line=1.-smoothstep(.028,.07,arc);
			float rim=1.-smoothstep(.082,.124,arc);
			c=mix(c,vec3(.427,.267,.13),wing*rim);
			c=mix(c,vec3(.974,.789,.432),wing*line);
			float charge=smoothstep(.08,.38,wing_lift);
			EMISSION+=wing*line*(vec3(.15,.083,.012)+vec3(.23,.81,1.)*charge);
		}
	}
	if(layer==2){
		float beam=.5+.5*cos(world.y*3.1-TIME*1.12+world.x+world.z*.41);
		float cut=smoothstep(.91,.995,beam);
		c=mix(pow(c,vec3(1.33)),vec3(.025,.205,.605),.71*(1.-facing));
		EMISSION=c*(.12+.18*beam)+vec3(.124,.364,.497)*fresnel;
		EMISSION+=vec3(.62,.85,.96)*cut*(.03+.33*pow(facing,4.));
	}
	if(layer==11){
		vec3 n=mat3(INV_VIEW_MATRIX)*NORMAL;
		vec2 axis=normalize(n.xz+vec2(.0001,.0002));
		vec2 timber=vec2(dot(p,axis),dot(p,vec2(-axis.y,axis.x)));
		float wood=texture(grain,timber*vec2(.44,.043)).r;
		c=pow(c,vec3(.71))*(.67+.61*wood)*vec3(.944,1.04,1.18);
	}
	if(layer==14){
		c=vec3(.172,.307,.214);
		if(COLOR.a>.5){
			// The same beveled flagstones as the column caps, with a dressed
			// limestone course following the twelve edges of the foundation.
			float paving=texture(grain,p*.147).g;
			float wear=texture(vapor,p*.15).r;
			vec2 q=abs(UV);
			q=vec2(max(q.x,q.y),min(q.x,q.y));
			float rim=max(dot(q,vec2(.707107)),dot(q,vec2(.965926,.258819)));
			c=mix(vec3(.58,.615,.69),vec3(.82,.795,.705),wear)*(.32+1.15*paving);
			c=mix(c,vec3(.36,.54,.39),.46*smoothstep(.57,.76,wear)*smoothstep(1.7,3.4,rim));
			c*=1.-.44*(1.-smoothstep(.012,.053,abs(rim-3.08)));
			c*=1.+.22*smoothstep(3.09,3.14,rim)-.26*smoothstep(3.32,3.4,rim);
		}
	}
	if(layer==9 || layer==5) EMISSION=vec3(.4,.68,.77);
	ALBEDO=c*.73;
	EMISSION+=c*.315+vec3(.035,.047,.079);
	ROUGHNESS=.88;
}
