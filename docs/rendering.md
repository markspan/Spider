# Rendering

OpenGL 3.3 core, using only the bindings in PySide6.

![Low camera angle showing depth of field](images/low_angle.png)

## Everything is instanced

The model layer describes a frame as arrays of 16-float instances
(`model/primitives.py`):

| Kind | Mesh | Placed by | Used for |
|---|---|---|---|
| `tube` | unit capsule | two points and two radii | legs, fangs, twigs, antennae |
| `ball` | icosphere | centre and three axes | eyes, joints, insect bodies |
| `abdomen`, `carapace` | deformed icosphere | same | the spider's body |
| `rock` | noisy icosphere | same | pebbles |
| `wing` | leaf-shaped sheet | same | insect wings |

Each kind needs one draw call per pass. The animated part of a frame is only a
few hundred instances, so building it in Python takes about a millisecond.
Scenery is uploaded once.

For blobs the three axes must be orthogonal. The shaders can then transform
normals by dividing each component by that axis's squared length.

## Passes

1. **Shadow map.** All opaque surfaces from the sun, orthographically, into an
   `R32F` texture around the spider. Hair is not drawn into it.
2. **Scene**, into a multisampled `RGBA16F` target:
   surfaces, then ground (after surfaces, so hidden pixels are not shaded),
   then hair, then alpha-blended wings. **Alpha stores linear view depth**,
   which is why wings are blended with alpha writes switched off.
3. **Resolve** to a single-sample texture.
4. **Depth of field** at half resolution: an 18-sample spiral gather. A sample
   contributes only if its own blur reaches the pixel, so a sharp spider does
   not smear into the background.
5. **Composite** to the window: blur mix, exposure, vignette, ACES-style tone
   curve, slight colour grading, gamma and dithering grain.

Colours are linear until the last pass. Material colours are written as sRGB hex
and converted in `materials._rgb`.

## Hair

Hair meshes are generated in the same unit space as their surfaces
(`meshes.tube_hairs`, `meshes.blob_hairs`), so one mesh serves every instance
and follows any stretching.

- Each hair is a ribbon of three triangles that turns to face the camera.
- Its vertex shader bends it from the surface normal towards the *flow*: along
  the leg, or towards the rear on the body.
- The *Hair bristle* setting (`uBristle`) controls how upright and unruly the
  hairs are. *Hair length* sets their length. Hairs have no physics.
- **Each hair's random direction must come from coordinates fixed to its body
  part.** An earlier version derived it from world position, so hairs jumped to
  new directions whenever the spider moved. A still picture cannot show this;
  `tests/test_render.py` moves the spider and camera together and requires the
  picture to stay the same.
- About 7 % are long guard hairs.
- Tube roots extend past both ends onto the rounded caps; without that, the
  knees look bald. `CAP_RANGE` in `meshes.py` and `hair_tube.vert` must match.
- Hairs are stored in random order. Quality presets draw only a leading
  fraction and widen hairs to compensate.
- Ribbons never get thinner than about 0.7 pixel, which limits shimmer.
- Lighting is Kajiya-Kay (based on the strand direction), with darkening near
  the root and a rim glow through the tips.
- **Shadows are sampled per vertex near the root.** Sampling per pixel across
  hundreds of thousands of thin triangles cost far more.

## Lighting and shadows

Surfaces use one sun, a sky/ground-bounce ambient term, a GGX highlight and a
simple sky reflection for glossy parts such as eyes, fangs and beetle shells.

Shadows use a percentage-closer soft shadow: six samples find the average
blocker depth, and the filter radius grows with the blocker's distance. The
sample disc is rotated per pixel, trading banding for fine noise. Pixels with
no blocker stop after the search.

The ground also darkens near up to 24 spheres standing in for the body, feet
and prey (analytic contact occlusion). Pixels outside a circle around them skip
the loop.

Pattern functions in `surface.frag` work in each part's local space, so
markings move with the body: leg bands, carapace rim and grooves, iridescence,
compound eyes, stone and wing veins.

## Ground

`bake.frag` runs three times at start-up:

| Pass | Texture | Contents |
|---|---|---|
| 0 | 2048², `RGBA16F` | soil colour: sand grains, stones, crumbs |
| 1 | 2048², `RGBA8` | normal from the height field, and cavity shading |
| 2 | 512², `RGBA8` | large-scale variation |

One texture covers 36 units and tiles seamlessly. `ground.frag` mixes it with a
rotated, rescaled copy of itself using a noise mask to hide repetition.

Two pitfalls led to the current noise code:

- **Floating-point `mod()` produced straight seams** on an Intel GPU, by
  returning the period itself instead of zero. Hashing and wrapping now use
  integers.
- **Stones drawn from the nearest Voronoi cell were sliced** along cell
  borders. `scatter()` tests all nine neighbouring cells and draws whole discs.

## Quality presets

| | low | medium | high | ultra |
|---|---|---|---|---|
| render scale | 0.66 | 0.80 | 1.00 | 1.00 |
| MSAA samples | off | 2 | 4 | 8 |
| shadow map | 1024 | 1536 | 2048 | 4096 |
| shadow filter samples | 4 | 6 | 9 | 16 |
| fraction of hairs | 0.22 | 0.40 | 0.62 | 1.00 |
| depth of field | no | yes | yes | yes |

The driver may provide fewer MSAA samples than requested. `AutoQuality` ignores
the first seconds, averages over 2.5 s and only ever steps down.

## Performance notes

On the integrated test GPU the scene pass dominates: shading the full-screen
ground and the bandwidth of a multisampled half-float target. Render scale and
sample count are therefore the strongest controls.

## PySide6 and GLSL notes

- `noise3` is a built-in GLSL function name; the helper is `valueNoise`.
- `QOpenGLExtraFunctions` lacks a usable `glBufferData`; buffers use
  `QOpenGLBuffer`.
- Buffer offsets must be passed as `shiboken6.VoidPtr`.
- `glUniform4fv` takes a flat Python list, not a NumPy array.
- Qt's `offscreen` platform plugin usually has no OpenGL, so headless rendering
  uses the normal plugin with a `QOffscreenSurface`.
- Shader files support `#include "file.glsl"` (`gl.shader_source`).
