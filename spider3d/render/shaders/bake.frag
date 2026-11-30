#version 330 core
// Bakes a seamlessly tiling soil texture once at start-up.
// uPass 0: albedo (rgb) and roughness.  uPass 1: normal (rgb) and cavity.
// uPass 2: three independent low-frequency noises for large-scale variation.
in vec2 vUv;
out vec4 fragColour;
uniform int uPass;

// Integer hashing and wrapping are exact.  (Floating-point mod() can return
// the period itself instead of zero on some GPUs, which shows up as straight
// seams in the texture.)
vec2 hashCell(ivec2 cell) {
    uvec2 v = uvec2(cell) * 1664525u + 1013904223u;
    v.x += v.y * 1664525u;
    v.y += v.x * 1664525u;
    v ^= v >> 16u;
    v.x += v.y * 1664525u;
    v.y += v.x * 1664525u;
    v ^= v >> 16u;
    return vec2(v >> 8u) / 16777216.0;
}

// Cell coordinates (never below -period) wrapped into [0, period).
ivec2 wrapCell(ivec2 cell, int period) {
    return (cell + period) % period;
}

// Value noise that repeats every `period` cells.
float tileNoise(vec2 uv, float period) {
    vec2 p = uv * period;
    vec2 f = fract(p);
    ivec2 i = ivec2(floor(p));
    int n = int(period + 0.5);
    f = f * f * (3.0 - 2.0 * f);
    // uv may exceed 1 slightly (warping), so wrap twice the period safely.
    float a = hashCell(wrapCell(i, n)).x;
    float b = hashCell(wrapCell(i + ivec2(1, 0), n)).x;
    float c = hashCell(wrapCell(i + ivec2(0, 1), n)).x;
    float d = hashCell(wrapCell(i + ivec2(1, 1), n)).x;
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float tileFbm(vec2 uv, float period) {
    float sum = 0.0, weight = 0.5;
    for (int o = 0; o < 5; ++o) {
        sum += weight * tileNoise(uv, period);
        period *= 2.0;
        weight *= 0.5;
    }
    return sum;
}

// Tiling Voronoi: distance to the nearest point, its random id, edge distance.
vec3 grains(vec2 uv, float period) {
    vec2 p = uv * period;
    vec2 f = fract(p);
    ivec2 i = ivec2(floor(p));
    int n = int(period + 0.5);
    float first = 9.0, second = 9.0, id = 0.0;
    for (int y = -1; y <= 1; ++y)
        for (int x = -1; x <= 1; ++x) {
            vec2 o = vec2(x, y);
            vec2 h = hashCell(wrapCell(i + ivec2(x, y), n) + n);
            float d = length(o + h - f);
            if (d < first) { second = first; first = d; id = h.x * 7.13 + h.y; }
            else if (d < second) second = d;
        }
    return vec3(first, fract(id), second - first);
}

// Scattered discs on a tiling grid.  Every neighbouring cell is tested, so a
// disc is never cut off where it meets the next cell (unlike a Voronoi lookup).
// Returns (distance / radius, random value, radius) of the most covering disc.
vec3 scatter(vec2 uv, float period, float rarity, vec2 radii, float ragged) {
    vec2 p = uv * period;
    vec2 f = fract(p);
    ivec2 i = ivec2(floor(p));
    int n = int(period + 0.5);
    vec3 best = vec3(9.0, 0.0, 0.0);
    for (int y = -1; y <= 1; ++y)
        for (int x = -1; x <= 1; ++x) {
            ivec2 cell = wrapCell(i + ivec2(x, y), n);
            vec2 trait = hashCell(cell + 3 * n);
            if (trait.x < rarity) continue;
            float radius = mix(radii.x, radii.y, trait.y);
            vec2 centre = vec2(x, y) + hashCell(cell + n);
            float d = (length(centre - f) + ragged) / radius;
            if (d < best.x)
                best = vec3(d, fract(trait.x * 91.0 + trait.y * 13.0), radius);
        }
    return best;
}

// Height in world units, plus the colour of the surface at uv.
float surface(vec2 uv, out vec3 colour) {
    vec2 warp = vec2(tileFbm(uv + 0.37, 9.0), tileFbm(uv + 0.71, 9.0)) - 0.5;
    float broad = tileFbm(uv + warp * 0.07, 5.0);
    float height = broad * 0.55 + tileFbm(uv, 26.0) * 0.16;

    vec3 earth = pow(vec3(0.25, 0.185, 0.135), vec3(2.2));
    vec3 sand = pow(vec3(0.47, 0.385, 0.285), vec3(2.2));
    colour = mix(earth, sand, smoothstep(0.32, 0.68, broad + (tileFbm(uv, 37.0) - 0.5) * 0.5));

    // Sand grains.
    vec3 fine = grains(uv + warp * 0.019, 470.0);
    float dome = max(1.0 - fine.x * fine.x * 1.7, 0.0);
    height += dome * 0.028;
    colour *= 0.84 + 0.34 * fine.y;
    if (fine.y > 0.988) colour = mix(colour, vec3(0.20, 0.16, 0.11), 0.45);
    if (fine.y < 0.06) colour *= 0.5;

    // Small half-buried stones.
    vec3 stones = scatter(uv + warp * 0.02, 64.0, 0.80, vec2(0.17, 0.40),
                          (tileNoise(uv, 190.0) - 0.5) * 0.13);
    float body = 1.0 - smoothstep(0.62, 1.0, stones.x);
    if (body > 0.0) {
        float dome = sqrt(max(1.0 - stones.x * stones.x, 0.0));
        height += body * dome * stones.z * 0.6;
        vec3 stone = mix(vec3(0.030, 0.020, 0.013), vec3(0.17, 0.13, 0.09),
                         stones.y);                              // linear light
        stone *= 0.75 + 0.5 * tileNoise(uv, 420.0);
        colour = mix(colour, stone, body);
    }

    // Dark crumbs of organic matter.
    vec3 crumbs = scatter(uv + warp * 0.03 + 0.5, 90.0, 0.9, vec2(0.16, 0.3),
                          (tileNoise(uv, 260.0) - 0.5) * 0.2);
    float crumb = 1.0 - smoothstep(0.55, 1.0, crumbs.x);
    colour = mix(colour, vec3(0.035, 0.022, 0.014), crumb * 0.85);
    height += crumb * 0.05;
    return height;
}

void main() {
    if (uPass == 2) {
        fragColour = vec4(tileFbm(vUv, 16.0), tileFbm(vUv + 0.31, 10.0),
                          tileFbm(vUv + 0.67, 16.0), 1.0);
        return;
    }
    vec3 colour;
    float height = surface(vUv, colour);
    if (uPass == 0) {
        fragColour = vec4(colour, 0.9);
    } else {
        float step = 1.0 / 2048.0;
        float tile = 36.0;                    // world units per texture
        vec3 unused;
        float hx = surface(vUv + vec2(step, 0.0), unused);
        float hy = surface(vUv + vec2(0.0, step), unused);
        vec3 normal = normalize(vec3(-(hx - height), -(hy - height), step * tile));
        float cavity = clamp(0.55 + height * 0.75, 0.0, 1.0);
        fragColour = vec4(normal * 0.5 + 0.5, cavity);
    }
}
