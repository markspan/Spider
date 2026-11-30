// Camera uniforms, the material table and noise helpers.
uniform mat4 uViewProj;
uniform vec3 uEye;
uniform vec3 uViewDir;        // camera forward, for linear depth

uniform vec4 uBase[24];       // skin rgb, roughness
uniform vec4 uAccent[24];     // accent rgb, pattern id
uniform vec4 uHairColour[24]; // hair rgb, specular strength
uniform vec4 uTip[24];        // tip rgb, opacity or iridescence

float viewDepth(vec3 world) { return dot(world - uEye, uViewDir); }

float hash13(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.zyx + 31.32);
    return fract((p.x + p.y) * p.z);
}

float valueNoise(vec3 p) {
    vec3 i = floor(p);
    vec3 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(hash13(i), hash13(i + vec3(1, 0, 0)), f.x),
                   mix(hash13(i + vec3(0, 1, 0)), hash13(i + vec3(1, 1, 0)), f.x), f.y),
               mix(mix(hash13(i + vec3(0, 0, 1)), hash13(i + vec3(1, 0, 1)), f.x),
                   mix(hash13(i + vec3(0, 1, 1)), hash13(i + vec3(1, 1, 1)), f.x), f.y),
               f.z);
}

float fbm3(vec3 p) {
    return 0.55 * valueNoise(p) + 0.3 * valueNoise(p * 2.13 + 7.1)
         + 0.15 * valueNoise(p * 4.37 + 3.3);
}

// Fraction of a tube segment that takes the accent colour.
float bandMask(float t, vec2 band) {
    return smoothstep(band.x - 0.07, band.x + 0.05, t)
         * (1.0 - smoothstep(band.y - 0.05, band.y + 0.07, t));
}
