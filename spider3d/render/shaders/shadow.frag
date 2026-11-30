#version 330 core
// Writes light-space depth into the shadow map.
out vec4 fragColour;

void main() {
    fragColour = vec4(gl_FragCoord.z, 0.0, 0.0, 1.0);
}
