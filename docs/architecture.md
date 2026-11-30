# Architecture

## Layers

```
            config.py            settings and their ranges
               |
   sim/  --------------------    behaviour, gait, IK, prey     standard library
    |            |
 model/        view/             geometry | camera, picking    + NumPy
    \            /
       render/                   OpenGL passes and shaders     + PySide6
          |
         ui/                     window, panel, input          + PySide6
```

Two rules keep this modular, and `tests/test_architecture.py` enforces them:

1. A layer only imports the layers it is allowed to (the table in that test).
2. Third-party packages are limited per layer. In particular `sim` uses none,
   so it runs and is tested without a GPU or a window.

## Module map

| Module | Responsibility |
|---|---|
| `config` | `Settings` dataclass, slider descriptions, species names |
| `sim.vec` | `Vec3`, angle and easing helpers, `Spring` |
| `sim.anatomy` | Leg dimensions, hip positions, tetrapod groups |
| `sim.ik` | Pose one leg for a foot position |
| `sim.gait` | When and where each foot steps |
| `sim.behaviour` | Steering rules: desired speed and turn rate |
| `sim.spider` | State machine, body motion, posture, special poses |
| `sim.prey` | Insect behaviour |
| `sim.world` | Fixed-step loop, catching and eating |
| `sim.pose` | The data the simulation hands to everything else |
| `model.primitives` | Instance record layouts |
| `model.materials` | Colours and surface properties per species |
| `model.spider_model`, `prey_model`, `scenery` | Poses to primitives |
| `view.camera` | Camera and light matrices, screen-to-ground rays |
| `view.picking` | Which body part is under the mouse |
| `render.gl` | Shader, mesh and framebuffer wrappers |
| `render.meshes` | Unit meshes and hair fields |
| `render.renderer` | The render passes |
| `render.quality` | Presets and automatic step-down |
| `render.offscreen` | Rendering without a window |
| `ui.controls` | Input to world actions (no widgets, so testable) |
| `ui.window`, `ui.panel`, `ui.theme` | Widgets |
| `app` | Command line |

## One frame

```
SpiderView.paintGL
  |- camera.update(settings, target)
  |- controller.update_pointer()      mouse -> ground point -> world
  |- world.advance(elapsed)           zero or more 1/120 s steps
  |     |- prey.step()
  |     '- spider.step(dt, target)    mode -> motion -> posture -> feet -> IK
  '- renderer.render(world, ...)
        |- spider.pose(), prey.pose()          plain data
        |- model builders -> Batch -> arrays   (n, 16) float32 per kind
        '- upload instances, run the passes
```

The contract between the simulation and the graphics is `sim.pose`
(`SpiderPose` and `PreyPose`). The renderer reads no other animation state
except the spider's position and clock.

## State and threading

Everything runs on the Qt GUI thread. Redraws are driven by `frameSwapped`, so
they follow the display's refresh rate. The simulation uses fixed steps and
discards time beyond 0.1 s, so a stall cannot make the spider jump across the
screen. All randomness comes from `World.rng`; with a seed and the same inputs
at the same steps, a run repeats exactly.

`Settings` is a single mutable object shared by all layers. The panel writes to
it and everything else reads it on the next step or frame.

## Extending

**A slider.** Add a field to `Settings` and a `SliderSpec` to `SLIDERS`, then
read the field where needed. The panel picks it up, and the behaviour tests
exercise both extremes automatically.

**A species.** Add its name to `config.SPECIES` and eight colours to
`materials._SCHEMES`: carapace, rim, abdomen, abdomen hair, leg, band, leg
hair and hair tip. The command line and panel update themselves.

**An insect.** Add the kind to `sim.prey.KINDS`, `_CRAWL_SPEED` and
`_BODY_HEIGHT`, and write a builder in `model.prey_model`. Build it from the
existing primitives.

**A manoeuvre.** Add a `Mode` in `sim.spider`; handle how it ends in
`_update_mode`, how the body moves in `_move_body`, how it is carried in
`_update_posture` and, if the gait should not place the feet, in
`_place_feet`. Bind a key in `ui.controls.Controller.key_down`.

**A primitive.** Add the kind to `model.primitives.BLOB_KINDS` and either a
deformation in `render.meshes.DEFORMS` or a mesh in `Renderer._surface_mesh`.
Give it a subdivision level in `SURFACE_LEVELS`.

**A material or pattern.** Add to `Mat` (there are 24 slots) and a row in
`materials.table`. A new `Pattern` also needs a branch in `surface.frag`.
