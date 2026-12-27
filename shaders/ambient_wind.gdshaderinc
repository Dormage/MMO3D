// Broad wind front travels towards +X / +Z. Individual stems and cloth
// retain their higher-frequency flutter on top of this shared motion.
float breeze(vec2 p, float t) {
	float phase = t*1.41-dot(p,vec2(.31,.142));
	return .26 + .66*sin(phase) + .28*sin(phase*1.69 + p.y*.14);
}
