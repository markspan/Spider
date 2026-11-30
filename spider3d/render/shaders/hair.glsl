// Shared by the two hair vertex shaders: bends a hair and makes it a ribbon.
uniform float uHairWidth;     // world units at the root
uniform float uBristle;       // 0 lies flat; larger is upright and unruly
uniform float uPixelWorld;    // world size of one pixel at unit distance
uniform sampler2D uShadowMap;
uniform mat4 uShadowMatrix;
uniform float uShadowTexel;

out float vShadow;            // sunlight reaching this hair

out vec3 vWorld;
out vec3 vTangent;
out vec3 vNormal;
out float vHair;              // 0 at the root, 1 at the tip
out float vRandom;
out float vAccent;
flat out int vMaterial;
flat out float vGuard;

// Shadowing is found once per vertex near the root: far cheaper than doing it
// for every pixel of hundreds of thousands of thin triangles.
float hairShadow(vec3 point) {
    vec4 clip = uShadowMatrix * vec4(point, 1.0);
    vec3 p = clip.xyz / clip.w * 0.5 + 0.5;
    if (any(lessThan(p.xy, vec2(0.0))) || any(greaterThan(p.xy, vec2(1.0))))
        return 1.0;
    float lit = 0.0;
    for (int i = 0; i < 4; ++i) {
        vec2 offset = vec2((i & 1) * 2 - 1, (i >> 1) * 2 - 1) * uShadowTexel * 3.5;
        lit += step(p.z - 0.0025, textureLod(uShadowMap, p.xy + offset, 0.0).r);
    }
    return lit * 0.25;
}

// `seed` and `part` must stay fixed to the body part: `seed` identifies the
// hair in the part's own coordinates and `part` holds the part's unit axes.
// (Anything derived from world position would give every hair a new direction
// whenever the spider moved.)
void emitHair(vec3 root, vec3 normal, vec3 flow, float len, float k,
              float side, vec3 traits, vec3 seed, mat3 part) {
    // Leave the surface at an angle, then curve over along the flow direction.
    vec3 jitter = part * (vec3(hash13(seed * 31.7 + traits.y * 5.0),
                               hash13(seed * 17.3 + 4.0),
                               hash13(seed * 23.1 + 9.0)) - 0.5);
    float upright = mix(0.75, 1.15, traits.z) * (0.3 + 0.7 * uBristle);
    vec3 start = normalize(normal * upright + flow * 0.8
                           + jitter * 0.75 * uBristle);
    vec3 bend = flow * 0.45 - normal * 0.2;
    vec3 point = root + (start * k + bend * k * k) * len;
    vec3 tangent = normalize(start + 2.0 * bend * k);

    vec3 toEye = uEye - point;
    float distance = length(toEye);
    vec3 across = normalize(cross(tangent, toEye));
    // Never thinner than about 0.7 pixel, to limit shimmering.
    float width = max(uHairWidth * (1.0 - 0.75 * k), distance * uPixelWorld * 0.35);
    point += across * side * width * 0.5;

    vWorld = point;
    vShadow = hairShadow(root + normal * len * 0.45);
    vTangent = tangent;
    vNormal = normal;
    vHair = k;
    vRandom = traits.y;
    vGuard = traits.z;
    gl_Position = uViewProj * vec4(point, 1.0);
}
