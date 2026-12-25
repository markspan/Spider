# Spider

A Python/PySide6 version of `spider.swf`, an interactive spider by
**Tomas Eriksson**. The artwork and behaviour are theirs; ask them before
sharing or publishing this port.

## Run

Needs Python 3.9 or newer, and the original artwork in an `assets/` folder next
to `spider.py`. The artwork is not included here; without it the program does
not start.

```powershell
pip install PySide6
```

```powershell
python spider.py
```

To use your own picture as the ground:

```powershell
python spider.py --background C:\path\to\picture.jpg
```

## Controls

| Action | Effect |
|---|---|
| Move the mouse | The spider walks towards the pointer |
| Drag the body or a leg | Move the spider (a leg held for 10 s makes it jump free) |
| Double-click, or Space | Add an insect for it to hunt |
| Mouse wheel | Change the view angle |
| **Options..** | Show or hide the settings panel |
| User control: arrow keys | Walk and turn |
| User control: hold and release Space | Crouch, then jump (steer with left/right) |
| User control: G | Spinning move |
| A | Stand tall |
| F11 / Esc | Enter / leave full screen |

## Files

- `creature.py`: the simulation (leg inverse kinematics, gait, hunting,
  jumping). No GUI code.
- `spider.py`: drawing, settings panel and input.
- `assets/`: the bitmaps extracted from the SWF (not included).

## Differences from the Flash file

- **Ground:** the SWF downloaded a Flickr photograph when it started. It is not
  inside the file, so a sandy surface is generated instead.
- **Site lock:** the original only ran when loaded from
  `onemotion.s3.amazonaws.com`. The port has no such check.
- **Blur:** the depth-of-field blur is approximated by down- and up-scaling.
- **Quality:** Flash lowered the blur quality when the frame rate dropped; that
  is not ported. An unused drawing function in the SWF is also left out.
- **Rendering:** sprites are drawn smoothed (the original used Flash's low
  quality setting).
- **Full screen:** F11 is an added shortcut.
