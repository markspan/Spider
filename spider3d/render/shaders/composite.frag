#version 330 core
// Mixes in the blur, then applies exposure, tone mapping, vignette and grain.
in vec2 vUv;
out vec4 fragColour;

uniform sampler2D uScene;
uniform sampler2D uBlurred;
uniform int uUseBlur;
uniform float uTime;
uniform float uAspect;
uniform float uExposure;

// Narkowicz's fit of the ACES filmic curve.
vec3 aces(vec3 x) {
    return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}

void main() {
    vec3 colour = texture(uScene, vUv).rgb;
    if (uUseBlur != 0) {
        vec4 soft = texture(uBlurred, vUv);
        colour = mix(colour, soft.rgb, smoothstep(0.6, 2.2, soft.a));
    }
    colour *= uExposure;
    vec2 off = (vUv - 0.5) * vec2(uAspect, 1.0);
    colour *= 1.0 - 0.42 * smoothstep(0.35, 1.15, length(off));
    colour = aces(colour);
    // A touch of warmth in the light, cool in the shade.
    float luma = dot(colour, vec3(0.2126, 0.7152, 0.0722));
    colour *= mix(vec3(0.96, 0.99, 1.05), vec3(1.03, 1.0, 0.96), smoothstep(0.05, 0.6, luma));
    colour = pow(colour, vec3(1.0 / 2.2));
    float grain = fract(sin(dot(gl_FragCoord.xy + fract(uTime) * 91.7,
                                vec2(12.9898, 78.233))) * 43758.5453);
    colour += (grain - 0.5) * (1.6 / 255.0);
    fragColour = vec4(colour, 1.0);
}
