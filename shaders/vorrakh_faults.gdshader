shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_mix;

// Local polar coordinates keep the warning boundary exactly at the hit radius.
uniform float charge;
uniform float age = -1.0;
uniform bool nova;
float hash(vec2 p) {
	return fract(sin(dot(p,vec2(33.37,71.19)))*1349.71);
}
float noise_at(vec2 p) {
	vec2 i=floor(p), f=fract(p);
	f=f*f*(3.0-2.0*f);
	return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
	           mix(hash(i+vec2(0,1)),hash(i+vec2(1)),f.x),f.y);
}
void fragment() {
	vec2 p=UV*2.0-1.0;
	float r=length(p);
	if (r>1.0) discard;
	float a=atan(p.y,p.x+0.00001);
	float t=max(age,0.0);
	float hit=step(0.0,age);
	float n=noise_at(p*12.0)+0.34*noise_at(p*37.0);
	float ray=a/TAU*(nova?13.0:7.0);
	float seam=ray+0.43*n+0.13*sin(16.0*r+3.0*a);
	float d=abs(fract(seam)-0.5);
	float branch=abs(fract(seam+0.7*n-2.7*r)-0.5);
	d=min(d,branch*1.7+0.16*smoothstep(0.1,0.4,d));
	float width=(nova?0.022:0.038)/(r+0.24);
	float line=1.0-smoothstep(width,width+0.028,d);
	float halo=1.0-smoothstep(width,width+0.14,d);
	float span=mix(charge*0.82,0.96,hit);
	float reach=1.0-smoothstep(span-0.18,span,r+n*0.11);
	float arc=1.0-smoothstep(0.006,0.022,abs(r-0.975));
	float teeth=step(0.83,cos(a*24.0))*smoothstep(0.86,0.965,r);
	float warning=(arc+teeth)*(1.0-hit)*(0.65+0.35*charge);
	float shock=hit*(1.0-smoothstep(0.0,0.12,abs(r-1.0+exp(-t*7.0))))*exp(-t*4.0);
	float heat=mix(0.35+0.45*charge,1.9*exp(-t*1.8),hit);
	float glow=heat*line*reach;
	vec3 magma=mix(vec3(0.035,0.009,0.012),vec3(1.65,0.115,0.008),smoothstep(0.05,0.65,glow));
	magma+=vec3(1.0,0.78,0.19)*smoothstep(0.62,1.35,glow);
	ALBEDO=magma+vec3(2.4,0.93,0.18)*(warning+shock);
	ALPHA=clamp(warning+shock+reach*(halo*0.66+line)+0.11*charge*(1.0-hit),0.0,1.0)*(1.0-smoothstep(0.55,1.85,t));
}
