#version 330 core
// Hairs growing on tapered capsules.
#include "common.glsl"
#include "hair.glsl"

const float CAP_RANGE = 0.13;  // must match meshes.CAP_RANGE

layout(location = 0) in vec3 aRoot;    // t, cos a, sin a
layout(location = 1) in vec3 aTraits;  // length, random, guard
layout(location = 2) in vec2 aShape;   // along hair, ribbon side
layout(location = 4) in vec4 iA;
layout(location = 5) in vec4 iB;
layout(location = 6) in vec4 iC;
layout(location = 7) in vec4 iD;

void main() {
    vec3 span = iB.xyz - iA.xyz;
    float reach = length(span);
    vec3 axis = reach > 1e-5 ? span / reach : vec3(0, 0, 1);
    vec3 side = iC.xyz - axis * dot(iC.xyz, axis);
    if (dot(side, side) < 1e-6) side = cross(axis, vec3(0.37, 0.91, 0.18));
    vec3 u = normalize(side);
    vec3 w = cross(axis, u);

    // Offsetting the angle by the seed stops segments looking identical.
    float turn = iD.w * 2.399;
    float c = cos(turn), s = sin(turn);
    vec2 around = mat2(c, s, -s, c) * aRoot.yz;
    vec3 radial = u * around.x + w * around.y;
    // Values of t outside [0, 1] lie on the rounded ends of the capsule.
    float t = clamp(aRoot.x, 0.0, 1.0);
    float phi = (aRoot.x - t) / CAP_RANGE * 1.4;
    vec3 normal = radial * cos(phi) + axis * sin(phi);
    float radius = mix(iA.w, iB.w, t) * (1.0 + 0.09 * sin(3.14159 * t));
    vec3 root = iA.xyz + span * t + normal * radius * 0.9;

    vMaterial = int(iC.w + 0.5);
    vAccent = bandMask(t, iD.xy);
    emitHair(root, normal, axis, iD.z * aTraits.x, aShape.x, aShape.y, aTraits,
             aRoot + fract(iD.w * 0.137), mat3(axis, u, w));
}
