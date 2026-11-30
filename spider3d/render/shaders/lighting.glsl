// Sun, sky ambient, soft shadows and a GGX specular term.
uniform vec3 uSunDir;
uniform sampler2D uShadowMap;
uniform mat4 uShadowMatrix;
uniform float uShadowTexel;     // size of one shadow texel in uv units
uniform int uShadowTaps;

const vec3 SUN_COLOUR = vec3(3.35, 3.05, 2.65);
const vec3 SKY_COLOUR = vec3(0.50, 0.60, 0.80);
const vec3 BOUNCE_COLOUR = vec3(0.40, 0.29, 0.18);

vec3 ambientLight(vec3 n) {
    return mix(BOUNCE_COLOUR, SKY_COLOUR, n.z * 0.5 + 0.5);
}

const vec2 DISC[16] = vec2[](
    vec2(-0.613, 0.617), vec2(0.170, -0.040), vec2(-0.299, -0.792),
    vec2(0.646, 0.493), vec2(-0.651, -0.223), vec2(0.421, -0.650),
    vec2(-0.108, 0.352), vec2(0.791, -0.101), vec2(-0.885, 0.215),
    vec2(0.205, 0.868), vec2(0.038, -0.455), vec2(-0.438, 0.103),
    vec2(0.465, 0.121), vec2(-0.222, 0.939), vec2(0.797, -0.511),
    vec2(-0.706, -0.653));

// 1 = lit, 0 = shadowed.  The penumbra widens with the blocker distance, so
// feet cast crisp shadows and the raised body a soft one.
float sunShadow(vec3 world, vec3 normal) {
    vec4 clip = uShadowMatrix * vec4(world + normal * 0.07, 1.0);
    vec3 p = clip.xyz / clip.w * 0.5 + 0.5;
    if (any(lessThan(p.xy, vec2(0.0))) || any(greaterThan(p.xy, vec2(1.0))))
        return 1.0;
    float spin = 6.2831 * fract(52.98 * fract(dot(gl_FragCoord.xy,
                                                  vec2(0.0671, 0.0058))));
    mat2 rotate = mat2(cos(spin), sin(spin), -sin(spin), cos(spin));
    float reference = p.z - 0.0016;

    float blockers = 0.0;
    float sum = 0.0;
    for (int i = 0; i < 6; ++i) {
        float d = texture(uShadowMap, p.xy + rotate * DISC[i] * uShadowTexel * 18.0).r;
        if (d < reference) { sum += d; blockers += 1.0; }
    }
    if (blockers == 0.0) return 1.0;
    float gap = reference - sum / blockers;
    float radius = uShadowTexel * clamp(gap * 620.0, 1.6, 18.0);

    float lit = 0.0;
    for (int i = 0; i < uShadowTaps; ++i) {
        float d = texture(uShadowMap, p.xy + rotate * DISC[i] * radius).r;
        lit += step(reference, d);
    }
    return lit / float(uShadowTaps);
}

float ggxSpecular(vec3 n, vec3 v, vec3 l, float roughness, float f0) {
    vec3 h = normalize(v + l);
    float a = max(roughness * roughness, 0.002);
    float nh = max(dot(n, h), 0.0);
    float nv = max(dot(n, v), 0.05);
    float nl = max(dot(n, l), 0.0);
    float denom = nh * nh * (a * a - 1.0) + 1.0;
    float distribution = a * a / (3.14159 * denom * denom);
    float k = a * 0.5;
    float visibility = 1.0 / ((nv * (1.0 - k) + k) * (nl * (1.0 - k) + k));
    float fresnel = f0 + (1.0 - f0) * pow(1.0 - max(dot(h, v), 0.0), 5.0);
    return min(distribution * visibility * fresnel * 0.25, 30.0) * nl;
}
