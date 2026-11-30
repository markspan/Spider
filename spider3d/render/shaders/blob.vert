#version 330 core
// A unit shape placed by three scaled, mutually orthogonal axes.
#include "common.glsl"

layout(location = 0) in vec3 aPosition;
layout(location = 1) in vec3 aNormal;
layout(location = 4) in vec4 iA;       // centre, material
layout(location = 5) in vec4 iB;       // X axis, fur
layout(location = 6) in vec4 iC;       // Y axis, seed
layout(location = 7) in vec4 iD;       // Z axis

out vec3 vWorld;
out vec3 vNormal;
out vec3 vLocal;
out float vAlong;
flat out vec2 vBand;
flat out int vMaterial;
flat out float vSeed;

void main() {
    vWorld = iA.xyz + iB.xyz * aPosition.x + iC.xyz * aPosition.y
           + iD.xyz * aPosition.z;
    // Inverse transpose of an orthogonal basis with scale.
    vNormal = iB.xyz * (aNormal.x / max(dot(iB.xyz, iB.xyz), 1e-8))
            + iC.xyz * (aNormal.y / max(dot(iC.xyz, iC.xyz), 1e-8))
            + iD.xyz * (aNormal.z / max(dot(iD.xyz, iD.xyz), 1e-8));
    vLocal = aPosition;
    vAlong = aPosition.x;
    vBand = vec2(2.0);
    vMaterial = int(iA.w + 0.5);
    vSeed = iC.w;
    gl_Position = uViewProj * vec4(vWorld, 1.0);
}
