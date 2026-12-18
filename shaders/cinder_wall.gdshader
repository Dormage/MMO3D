shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;
uniform sampler2D stone : repeat_enable, filter_linear_mipmap;
varying vec3 w;
varying flat vec2 finish;

void vertex() {
	w=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
	finish=round(UV2);
	if(finish.x==25.) VERTEX.y+=.043*sin(w.z*2.15+TIME*2.3+w.x*.87);
}

void fragment() {
	if(!FRONT_FACING) NORMAL=-NORMAL;
	vec3 n=abs(mat3(INV_VIEW_MATRIX)*NORMAL);
	vec2 p=n.y>.68 ? w.xz : vec2(n.x>n.z?w.z:w.x,w.y);
	int id=int(finish.x);
	vec2 uv=p*vec2(.09,.116);
	vec4 g=texture(stone,uv);
	vec4 d=texture(stone,uv*.41+vec2(.384,.26));
	vec3 c=vec3(.23,.24,.31);
	vec3 glow=vec3(0.);
	float wet=0.;
	if(id<=5) {
		// Irregular blue slate, pale lintels, moss below the tide mark.
		if(id==1) c=vec3(.37,.326,.334);
		if(id==2) c=vec3(.175,.18,.234);
		if(id==3) c=vec3(.24,.283,.317);
		if(id==4) c=vec3(.575,.531,.458);
		if(id==5) c=vec3(.348,.306,.357);
		float face=.61+.37*g.a+.39*g.b;
		float moss=smoothstep(.45,.82,.59*d.r+.41*g.r)*(1.-smoothstep(2.4,6.7,w.y+g.r));
		c*=face*(.572+.443*g.g)*(.66+.51*d.r);
		// Darken rain streaks beneath broken parapets and around burned eaves.
		vec2 trail=vec2(p.x*.122,.018*w.y);
		float stain=texture(stone,trail).r;
		c*=1.-(1.-n.y)*(.24+.3*smoothstep(.417,.78,stain));
		c=mix(c,vec3(.094,.159,.119)*face,moss*.86);
		c*=1.-.31*finish.y*smoothstep(3.,7.,w.y+g.r*1.83);
		wet=.32*d.r;
	} else if(id<=10) {
		float stripe=sin(p.x*52.+d.r*17.+g.b*2.2);
		c=id==6?vec3(.421,.249,.144):vec3(.244,.118,.089);
		if(id==8) c=vec3(.117,.067,.071);
		if(id>=9) c=mix(vec3(.054,.045,.061),vec3(.36,.165,.065),smoothstep(.48,.79,g.r));
		c*=.47+.69*g.b+.42*d.r+.11*stripe;
		wet=id>=9?.78:.09;
	} else if(id<=14 || id==25) {
		c=vec3(.376,.026,.067);
		if(id==12) c=vec3(.804,.431,.113);
		if(id==13) c=vec3(.362,.16,.13);
		if(id==14) c=vec3(.122,.091,.218);
		if(id==25) {
			float v=w.z< -25.?-39.0:-12.57;
			vec2 local=vec2(w.x-4.,w.z-v);
			float edge=abs(local.y-.044*local.x);
			float seam=abs(fract(local.x*.58)-.5);
			float braid=abs(seam+abs(edge-2.67)-.34);
			float ink=max(1.-smoothstep(.032,.068,braid),1.-smoothstep(.026,.06,abs(edge-2.18)));
			c=mix(vec3(.278,.012,.042),vec3(.638,.308,.085),ink*.86);
			c*=.74+.28*smoothstep(0.,.16,seam)+.12*sin(local.x*7.7+TIME*1.7);
		}
		c*=.64+.35*g.b+.36*d.r;
	} else if(id<=16) {
		c=(id==16?vec3(.224,.105,.094):vec3(.12,.141,.201))*(.36+g.g*(g.r*.5+.6));
		wet=.44;
	} else if(id<=19) {
		c=(id==17?vec3(.423,.158,.061):vec3(.387,.248,.135))*(.55+g.b);
	} else if(id<=22) {
		c=mix(vec3(.089,.075,.103),vec3(.248,.156,.118),g.b*.51+d.r*.49);
		if(id==22) c=mix(c,vec3(.095,.16,.16)*(.5+g.b),g.r);
		if(id==21) c*=.47;
	} else if(id==23) {
		glow=vec3(1.91,.54,.042)*(1.+.22*sin(w.x+TIME*7.3));
	} else {
		c=mix(vec3(.038,.106,.112),vec3(.227,.25,.109),g.r);
	}
	vec3 half_dir=normalize(VIEW+mat3(VIEW_MATRIX)*normalize(vec3(-.5,1.,-.7)));
	ALBEDO=c;
	EMISSION=c*vec3(.221,.248,.292)+vec3(.048,.045,.055)+glow+
		wet*vec3(.21,.283,.32)*pow(max(0.,dot(NORMAL,half_dir)),21.);
	ROUGHNESS=.9;
}
