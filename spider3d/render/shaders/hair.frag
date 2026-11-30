#version 330 core
// Kajiya-Kay hair shading with rim light through the tips.
#include "common.glsl"
#include "lighting.glsl"

in vec3 vWorld;
in vec3 vTangent;
in vec3 vNormal;
in float vHair;
in float vRandom;
in float vAccent;
in float vShadow;
flat in int vMaterial;
flat in float vGuard;

out vec4 fragColour;

void main() {
    vec3 t = normalize(vTangent);
    vec3 n = normalize(vNormal);
    vec3 v = normalize(uEye - vWorld);
    vec4 hair = uHairColour[vMaterial];
    vec3 tip = uTip[vMaterial].rgb;
    int pattern = int(uAccent[vMaterial].w + 0.5);
    vec3 accent = uAccent[vMaterial].rgb;

    // Only some hair tips are pale, which gives the coat its grain.
    float pale = smoothstep(0.35, 1.0, vHair) * smoothstep(0.5, 1.0, vRandom);
    vec3 colour = mix(hair.rgb, tip, max(pale, vGuard * vHair * 0.7));
    if (pattern == 1)
        colour = mix(colour, accent * (0.8 + 0.6 * vRandom), vAccent);
    else if (pattern == 2)      // long rust-coloured abdomen hairs
        colour = mix(hair.rgb, tip, max(vGuard, step(0.9, vRandom)) * (0.35 + 0.65 * vHair));
    else if (pattern == 3)
        colour = mix(colour, accent, vAccent);
    colour *= 0.75 + 0.5 * vRandom;

    float shadow = vShadow;
    float tl = dot(t, uSunDir);
    float diffuse = sqrt(max(1.0 - tl * tl, 0.0));
    float wrap = clamp((dot(n, uSunDir) + 0.45) / 1.45, 0.0, 1.0);
    float th = dot(t, normalize(uSunDir + v));
    float shine = pow(sqrt(max(1.0 - th * th, 0.0)), 70.0);
    float occlusion = mix(0.35, 1.0, vHair)
                    * mix(0.5, 1.0, smoothstep(-0.2, 1.6, vWorld.z + n.z));

    vec3 lit = colour * (SUN_COLOUR * diffuse * wrap * shadow * 0.85
                         + ambientLight(n) * occlusion);
    lit += SUN_COLOUR * shine * wrap * shadow * hair.w * 0.07
         * mix(vec3(1.0), colour * 12.0, 0.5);
    float rim = pow(1.0 - abs(dot(n, v)), 3.0) * vHair;
    lit += tip * rim * (0.35 + 0.9 * shadow);

    fragColour = vec4(lit, viewDepth(vWorld));
}
