#version 330 core
// A large flat quad on z = 0.
uniform mat4 uViewProj;
uniform vec2 uCentre;
out vec3 vWorld;

void main() {
    vec2 corner = vec2(gl_VertexID & 1, (gl_VertexID >> 1) & 1) * 2.0 - 1.0;
    vWorld = vec3(uCentre + corner * 220.0, 0.0);
    gl_Position = uViewProj * vec4(vWorld, 1.0);
}
