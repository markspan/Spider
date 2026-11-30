#version 330 core
// Surface of a tapered capsule between two points.
#include "common.glsl"

layout(location = 0) in vec4 aShape;   // t, sin phi, cos phi * (cos a, sin a)
layout(location = 4) in vec4 iA;       // p0, r0
layout(location = 5) in vec4 iB;       // p1, r1
layout(location = 6) in vec4 iC;       // up, material
layout(location = 7) in vec4 iD;       // band from, band to, fur, seed

out vec3 vWorld;
out vec3 vNormal;
out vec3 vLocal;
out float vAlong;
flat out vec2 vBand;
flat out int vMaterial;
flat out float vSeed;

void main() {
    vec3 span = iB.xyz - iA.xyz;
    vec3 axis = length(span) > 1e-5 ? normalize(span) : vec3(0, 0, 1);
    vec3 side = iC.xyz - axis * dot(iC.xyz, axis);
    if (dot(side, side) < 1e-6) side = cross(axis, vec3(0.37, 0.91, 0.18));
    vec3 u = normalize(side);
    vec3 w = cross(axis, u);

    float t = aShape.x;
    float radius = mix(iA.w, iB.w, t) * (1.0 + 0.09 * sin(3.14159 * t));
    vec3 radial = u * aShape.z + w * aShape.w;
    vWorld = iA.xyz + span * t + (axis * aShape.y + radial) * radius;
    vNormal = axis * aShape.y + radial;
    vLocal = vec3(t * length(span), aShape.z * radius, aShape.w * radius);
    vAlong = t;
    vBand = iD.xy;
    vMaterial = int(iC.w + 0.5);
    vSeed = iD.w;
    gl_Position = uViewProj * vec4(vWorld, 1.0);
}
