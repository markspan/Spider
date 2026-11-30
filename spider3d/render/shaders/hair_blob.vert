#version 330 core
// Hairs growing on blob shapes, combed towards the rear.
#include "common.glsl"
#include "hair.glsl"

layout(location = 0) in vec3 aRoot;
layout(location = 1) in vec3 aNormal;
layout(location = 2) in vec3 aTraits;  // length, random, guard
layout(location = 3) in vec2 aShape;   // along hair, ribbon side
layout(location = 4) in vec4 iA;       // centre, material
layout(location = 5) in vec4 iB;       // X axis, fur
layout(location = 6) in vec4 iC;       // Y axis, seed
layout(location = 7) in vec4 iD;       // Z axis

void main() {
    vec3 local = aRoot * 0.97;
    vec3 root = iA.xyz + iB.xyz * local.x + iC.xyz * local.y + iD.xyz * local.z;
    vec3 normal = normalize(iB.xyz * (aNormal.x / dot(iB.xyz, iB.xyz))
                          + iC.xyz * (aNormal.y / dot(iC.xyz, iC.xyz))
                          + iD.xyz * (aNormal.z / dot(iD.xyz, iD.xyz)));
    vec3 back = -normalize(iB.xyz);
    vec3 flow = back - normal * dot(back, normal);

    vMaterial = int(iA.w + 0.5);
    int pattern = int(uAccent[vMaterial].w + 0.5);
    vAccent = 0.0;
    if (pattern == 3)        // pale fringe around the carapace
        vAccent = smoothstep(0.72, 0.95, length(aRoot.xy * vec2(0.98, 1.05)));
    mat3 part = mat3(normalize(iB.xyz), normalize(iC.xyz), normalize(iD.xyz));
    emitHair(root, normal, flow, iB.w * aTraits.x, aShape.x, aShape.y, aTraits,
             aRoot, part);
}
