#version 330 core
// Soil from the baked textures, with soft shadows and contact darkening.
#include "common.glsl"
#include "lighting.glsl"

in vec3 vWorld;
out vec4 fragColour;

uniform sampler2D uAlbedo;
uniform sampler2D uNormalMap;
uniform sampler2D uMacro;        // r: mix mask, g: brightness, b: warmth
uniform vec3 uBodyBounds;        // centre xy and radius of the occluders
uniform vec4 uOccluders[24];     // centre, radius
uniform int uOccluderCount;

// Ambient light blocked by nearby spheres standing in for the body.
float contactOcclusion(vec3 p) {
    float open = 1.0;
    if (distance(p.xy, uBodyBounds.xy) > uBodyBounds.z) return open;
    for (int i = 0; i < uOccluderCount; ++i) {
        vec3 d = uOccluders[i].xyz - p;
        float r = uOccluders[i].w;
        float distance2 = max(dot(d, d), r * r * 0.5);
        float cover = r * r / distance2 * clamp(d.z / sqrt(distance2) + 0.25, 0.0, 1.0);
        open *= 1.0 - clamp(cover * 0.85, 0.0, 0.9);
    }
    return open;
}

void main() {
    vec2 uv = vWorld.xy / 36.0;
    // Two differently placed copies, mixed by noise, hide the repetition.
    mat2 turn = mat2(0.8, 0.6, -0.6, 0.8);
    vec2 uv2 = turn * uv * 0.87 + vec2(0.37, 0.61);
    float pick = smoothstep(0.42, 0.58, texture(uMacro, vWorld.xy / 146.0).r);

    vec3 albedo = mix(texture(uAlbedo, uv).rgb, texture(uAlbedo, uv2).rgb, pick);
    vec4 first = texture(uNormalMap, uv);
    vec4 second = texture(uNormalMap, uv2);
    vec3 other = second.xyz * 2.0 - 1.0;
    other.xy = transpose(turn) * other.xy;
    vec3 n = normalize(mix(first.xyz * 2.0 - 1.0, other, pick));
    float cavity = mix(first.a, second.a, pick);

    vec2 macro = texture(uMacro, vWorld.xy / 230.0 + 0.29).gb;
    albedo *= mix(0.6, 1.18, smoothstep(0.25, 0.75, macro.x));
    albedo = mix(albedo, albedo * vec3(1.14, 0.97, 0.8),
                 smoothstep(0.45, 0.7, macro.y));

    vec3 v = normalize(uEye - vWorld);
    float shadow = sunShadow(vWorld, vec3(0.0, 0.0, 1.0));
    float contact = contactOcclusion(vWorld);
    float nl = max(dot(n, uSunDir), 0.0);
    vec3 colour = albedo * (SUN_COLOUR * nl * shadow * mix(0.75, 1.0, contact)
                            + ambientLight(n) * (0.45 + 0.7 * cavity) * contact);
    colour += SUN_COLOUR * shadow * 0.12 * ggxSpecular(n, v, uSunDir, 0.55, 0.03);

    fragColour = vec4(colour, viewDepth(vWorld));
}
