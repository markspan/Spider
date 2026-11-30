# Simulation

Everything here lives in `spider3d/sim` and uses only the standard library.

## Conventions

The ground is `z = 0`; `x` is right, `y` is away from the viewer and `z` is up.
Lengths are roughly centimetres, time is in seconds and angles are in radians.
Heading 0 faces `+x` and increases anticlockwise seen from above. The step is
fixed at 1/120 s (`world.TIME_STEP`).

## Anatomy

Each leg has six simulated segments (the trochanter is merged into the coxa):

```
hip - coxa - femur - patella - tibia - metatarsus - tarsus - foot
```

`anatomy.LEGS` lists L1 to L4, then R1 to R4. Each `LegSpec` holds the hip
position on the body, the direction and distance of the resting foot, the
segment lengths and a *tetrapod group*: L1 R2 L3 R4 form one group and
R1 L2 R3 L4 the other.

The spider-size setting scales lengths. *Body scale* changes only the body and
hip positions, and *leg reach* changes only where the feet rest.

## Inverse kinematics (`ik.py`)

Six segments have far more freedom than one foot position can determine, so
the solver adds anatomical preferences until the answer is unique. It needs no
iteration.

1. **Coxa.** It turns horizontally towards the goal, at most 38 degrees from
   its rest direction. All other segments lie in the vertical plane through the
   coxa's end and the goal.
2. **Foot end.** The tarsus and metatarsus take preferred slopes (24 and 62
   degrees downwards). As the goal approaches full reach, both turn smoothly
   (`stretch`, from 68 % to 97 % of total length) into line with it.
3. **Knee.** The femur and the straight chord across patella and tibia form a
   two-bone chain, solved with the law of cosines, taking the knee-up solution.
4. **Patella.** The chord is unfolded into patella and tibia with a fixed
   34-degree bend, giving the knee its rounded shape.

Every segment keeps its exact length. If the goal is out of range, the leg
extends towards it and `reached` is false; a held foot is then moved back to
what the leg can reach. The tests sweep a goal from folded to far out of reach
and check that no joint ever jumps.

## Gait (`gait.py`)

There is no gait clock. A planted foot stays exactly where it is while the body
moves over it, and its **error** is its horizontal distance from its *home*,
the ideal spot under the current body.

- A foot wants to step when its error passes 1.35 units (times size).
- It may lift only if no foot in the *other* tetrapod is in the air.
- Beyond 2.1 times the threshold it lifts anyway, unless a neighbouring leg on
  the same side is airborne.
- Feet that want to step are considered in order of urgency.
- The landing spot leads the home by the body's velocity and overshoots
  slightly, and is updated during the swing so turns stay accurate.
- The swing follows a quintic ease with a sine-shaped lift. Faster walking
  shortens it (0.075 to 0.24 s).
- After 0.35 s at rest the threshold halves, so the stance tidies itself.

The alternating four-and-four pattern emerges from these rules at speed; slow
movement produces irregular single steps.

## Behaviour (`spider.py`, `behaviour.py`)

| Mode | Entered by | Leaves when | Result |
|---|---|---|---|
| `ENTERING` | start | height under 1.6 x standing | `ROAMING` |
| `ROAMING` | default | — | follow, hunt or obey keys |
| `FEEDING` | mouth within reach of prey | 1.1 s | `ROAMING`, prey removed |
| `HELD_LEG` | grab a leg | release | `ROAMING` |
| | | 10 s | `LEAPING` |
| `HELD_BODY` | grab the body | release | `ROAMING` |
| `CROUCHING` | Space down (user control) | Space up | `LEAPING` |
| `LEAPING` | from crouch or a long hold | 0.55 s | `ROAMING`, with a landing dip |
| `SPINNING` | G (user control) | 0.95 s | `ROAMING`, after a full turn |

**Steering.** `behaviour.steer_towards` turns in proportion to the heading
error and walks more slowly while facing away. When following the pointer it
stops about 7.5 units short, backs off if the pointer comes too close, and
varies its pace with two slow sine waves. When hunting it does not hold back.
`steer_manually` handles the arrow keys and mirrors steering in reverse.

**Walking speed.** `pace` is the commanded speed and eases towards the
requested one. `velocity` is a smoothed measurement used by the gait and
posture.

## Posture

Body height, pitch and roll, and two abdomen angles are damped springs
(`vec.Spring`). Their targets add:

- walk bounce, proportional to speed;
- a lean from forward acceleration and a bank in turns;
- abdomen lag in turns and a nod after landing;
- mode-specific poses (crouch low, dip to feed, rise when held).

Dropping in uses plain gravity. Leaping and spinning follow a sine-shaped arc,
during which the feet move with the body, drawn partly in (`_pose_airborne`).

Smaller touches: breathing quickens after fast walking, the pedipalps probe the
ground as it walks and work rapidly while feeding, the fangs open to feed or
leap, and a resting spider sometimes taps a front leg.

## Prey (`prey.py`, `world.py`)

Insects alternate between resting and short crawls, and flies and moths
sometimes buzz their wings. The spider targets the nearest one. A catch happens
when the point in front of its fangs comes within 1.7 units (times size); the
insect is then drawn into the mouth and shrinks until feeding ends. At most 12
insects exist; adding another removes the oldest. In user control the spider
does not steer towards prey, but still eats what it walks onto.
