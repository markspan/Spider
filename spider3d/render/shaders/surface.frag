#version 330 core
// Skin, shell, eyes, stones and wings.  Alpha carries linear view depth.
#include "common.glsl"
#include "lighting.glsl"

in vec3 vWorld;
in vec3 vNormal;
in vec3 vLocal;
in float vAlong;
flat in vec2 vBand;
flat in int vMaterial;
flat in float vSeed;

out vec4 fragColour;

void main() {
    vec3 n = normalize(vNormal);
    vec3 v = normalize(uEye - vWorld);
    if (dot(n, v) < 0.0 && !gl_FrontFacing) n = -n;

    vec4 base = uBase[vMaterial];
    vec4 accent = uAccent[vMaterial];
    int pattern = int(accent.w + 0.5);
    float roughness = base.w;
    float specular = uHairColour[vMaterial].w;
    vec3 albedo = base.rgb;
    float opacity = 1.0;
    // Pattern space is local, so markings move with the body part.
    vec3 q = vLocal + vSeed;

    if (pattern == 0) {                 // mottled
        albedo = mix(albedo, accent.rgb, 0.45 * smoothstep(0.45, 0.8, fbm3(q * 3.1)));
    } else if (pattern == 1) {          // banded leg segments
        float band = bandMask(vAlong, vBand);
        float stripes = 0.75 + 0.25 * valueNoise(q * vec3(1.5, 9.0, 9.0));
        albedo = mix(albedo, accent.rgb, band * stripes);
    } else if (pattern == 2) {          // abdomen
        float speckle = smoothstep(0.62, 0.8, fbm3(vLocal * 9.0 + vSeed));
        albedo = mix(albedo, accent.rgb, speckle * 0.35);
    } else if (pattern == 3) {          // carapace: pale rim, radial grooves
        vec2 from = vLocal.xy - vec2(-0.12, 0.0);
        float angle = atan(from.y, from.x);
        float groove = pow(abs(sin(angle * 4.5 + 2.2 * valueNoise(q * 3.0))), 18.0)
                     * smoothstep(0.15, 0.45, length(from));
        float rim = smoothstep(0.66, 0.98, length(vLocal.xy * vec2(0.98, 1.05))
                               + 0.34 * (fbm3(q * 6.0) - 0.5));
        float velvet = smoothstep(0.35, 0.75, fbm3(q * 11.0));
        albedo = mix(albedo, accent.rgb * 0.22, velvet * 0.55);
        albedo = mix(albedo, accent.rgb * (0.3 + 0.45 * velvet), rim);
        albedo = mix(albedo, accent.rgb * 0.5, groove * 0.28 * (1.0 - rim));
    } else if (pattern == 4) {          // iridescent beetle
        float facing = max(dot(n, v), 0.0);
        vec3 film = 0.5 + 0.5 * cos(6.2831 * (facing * 1.3 + vec3(0.0, 0.33, 0.67)));
        albedo = mix(accent.rgb, albedo, facing) + film * 0.05 * uTip[vMaterial].w;
        float seam = smoothstep(0.012, 0.05, abs(vLocal.y));
        albedo *= mix(0.15, 1.0, max(seam, step(vLocal.z, 0.2)));
        roughness += 0.12 * valueNoise(q * 22.0);
    } else if (pattern == 5) {          // compound eye
        float cells = valueNoise(vLocal * 17.0);
        albedo = mix(albedo, accent.rgb, smoothstep(0.4, 0.75, cells));
    } else if (pattern == 6) {          // stone, wood, dry grass
        float broad = fbm3(vLocal * 1.7 + vSeed);
        albedo = mix(accent.rgb, albedo, smoothstep(0.3, 0.7, broad));
        albedo *= 0.7 + 0.6 * hash13(vec3(floor(vSeed), 3.0, 1.0));
        albedo *= 0.85 + 0.3 * valueNoise(vWorld * 11.0);
        n = normalize(n + 0.35 * (vec3(valueNoise(vWorld * 7.0), valueNoise(vWorld * 7.0 + 9.0),
                                       valueNoise(vWorld * 7.0 + 23.0)) - 0.5));
    } else if (pattern == 7) {          // wing: veins and bands
        float u = vLocal.x;
        float across = vLocal.y;
        float fan = abs(sin((across / (0.12 + u)) * 5.5));
        float vein = 1.0 - smoothstep(0.03, 0.16, fan);
        opacity = uTip[vMaterial].w;
        if (opacity > 0.8) {            // moth: scaled, with wavy bands
            float wave = sin(u * 19.0 + sin(across * 7.0) * 1.4 + vSeed);
            albedo = mix(albedo, accent.rgb, smoothstep(0.35, 0.95, wave) * 0.85);
            float spot = 1.0 - smoothstep(0.05, 0.09, length(vec2(u - 0.55, across * 0.7)));
            albedo = mix(albedo, accent.rgb * 0.4, spot);
            albedo *= 0.55 + 0.9 * fbm3(vec3(vLocal.xy * 24.0, vSeed));
            // Ragged, slightly see-through margin.
            float margin = fan > 0.0 ? smoothstep(0.82, 1.0, u) : 0.0;
            opacity *= 1.0 - margin * step(valueNoise(vec3(vLocal.xy * 60.0, 1.0)), 0.6);
        } else {
            albedo = mix(albedo, accent.rgb, vein);
            opacity = mix(opacity, 0.8, vein);
        }
        if (dot(n, v) < 0.0) n = -n;
    }

    float shadow = sunShadow(vWorld, n);
    float nl = max(dot(n, uSunDir), 0.0);
    // Cheap ambient occlusion: undersides and things near the ground.
    float occlusion = mix(0.45, 1.0, smoothstep(-0.2, 1.6, vWorld.z + n.z));
    vec3 colour = albedo * (SUN_COLOUR * nl * shadow + ambientLight(n) * occlusion);
    colour += SUN_COLOUR * shadow * specular * ggxSpecular(n, v, uSunDir, roughness, 0.045);
    // Sky reflection, which gives glossy parts their shape.
    float fresnel = 0.03 + 0.97 * pow(1.0 - max(dot(n, v), 0.0), 5.0);
    vec3 r = reflect(-v, n);
    float gloss = pow(1.0 - clamp(roughness, 0.0, 1.0), 2.0);
    vec3 sky = mix(BOUNCE_COLOUR * 0.35, SKY_COLOUR * 1.2, smoothstep(-0.2, 0.7, r.z));
    sky += vec3(2.4) * pow(max(dot(r, normalize(vec3(0.35, -0.5, 0.8))), 0.0), 60.0);
    colour += sky * fresnel * gloss * specular * occlusion;

    if (pattern == 7)
        fragColour = vec4(colour, opacity);
    else
        fragColour = vec4(colour, viewDepth(vWorld));
}
