// The front of a blade can overhang the paving by a few centimetres.
// Avoid sampling a terrain texture per vertex in the wind and shadow passes.
uniform vec3 courts[3];

bool on_paving(vec3 p) {
	if (dot(p,p) < 22.1) return true;
	for (int i=0; i<3; i++){
		vec3 d=p-courts[i];
		if (dot(d,d)<41.1 && d.y<1.) return true;
	}
	return false;
}
