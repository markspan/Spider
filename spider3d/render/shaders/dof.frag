#version 330 core
// Half-resolution gather blur.  Output alpha is the circle of confusion.
in vec2 vUv;
out vec4 fragColour;

uniform sampler2D uScene;      // rgb, linear depth
uniform vec2 uTexel;           // of the full-resolution scene
uniform float uFocus;          // depth that is perfectly sharp
uniform float uRange;          // half depth of the sharp zone
uniform float uStrength;
uniform float uMaxRadius;      // pixels

float confusion(float depth) {
    float away = max(abs(depth - uFocus) - uRange, 0.0) / max(depth, 1.0);
    return min(away * uStrength, uMaxRadius);
}

void main() {
    vec4 centre = texture(uScene, vUv);
    float radius = confusion(centre.a);
    vec3 sum = centre.rgb;
    float total = 1.0;
    const float GOLDEN = 2.39996;
    for (int i = 1; i < 18; ++i) {
        float r = sqrt(float(i) / 18.0) * uMaxRadius;
        float a = float(i) * GOLDEN;
        vec4 s = texture(uScene, vUv + vec2(cos(a), sin(a)) * r * uTexel);
        // A sample only spreads here if its own blur reaches this far, and
        // distant samples may not bleed over a sharp object in front.
        float reach = confusion(s.a);
        if (s.a > centre.a) reach = min(reach, radius * 2.0);
        float weight = smoothstep(r - 1.5, r + 1.5, reach);
        sum += s.rgb * weight;
        total += weight;
    }
    fragColour = vec4(sum / total, radius);
}
