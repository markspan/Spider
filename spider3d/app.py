"""Command line entry point.

``python -m spider3d`` opens the interactive window; ``--screenshot`` and
``--benchmark`` render without one.
"""
import argparse
import sys
import time

from .config import SPECIES, Settings


def parse_arguments(argv=None):
    """Parse the command line."""
    parser = argparse.ArgumentParser(
        prog='spider3d', description='An interactive 3D tarantula.')
    parser.add_argument('--quality', default='auto',
                        choices=('auto', 'low', 'medium', 'high', 'ultra'))
    parser.add_argument('--species', default='redknee', choices=tuple(SPECIES))
    parser.add_argument('--seed', type=int, help='reproducible behaviour')
    parser.add_argument('--fullscreen', action='store_true')
    parser.add_argument('--screenshot', metavar='FILE',
                        help='render one picture and exit')
    parser.add_argument('--seconds', type=float, default=4.0,
                        help='simulated time before the screenshot')
    parser.add_argument('--size', default='1600x1000', metavar='WxH',
                        help='picture size for --screenshot and --benchmark')
    parser.add_argument('--benchmark', action='store_true',
                        help='time every quality preset and exit')
    return parser.parse_args(argv)


def _picture_size(text):
    try:
        width, height = (int(part) for part in text.lower().split('x'))
    except ValueError:
        raise SystemExit(f'--size must look like 1600x1000, not {text!r}') from None
    return width, height


def _headless(args, settings):
    """Screenshot or benchmark."""
    from .render.offscreen import OffscreenRenderer
    from .render.quality import ORDER
    from .sim.world import TIME_STEP, World

    width, height = _picture_size(args.size)
    quality = 'ultra' if args.quality == 'auto' else args.quality
    offscreen = OffscreenRenderer(width, height, quality)
    world = World(settings, seed=args.seed if args.seed is not None else 3)
    world.set_pointer((9.0, -7.0, 0.0))
    for _ in range(int(args.seconds / TIME_STEP)):
        world.step()

    if args.screenshot:
        offscreen.draw(world, settings)
        if not offscreen.image().save(args.screenshot):
            raise SystemExit(f'could not write {args.screenshot}')
        print(f'wrote {args.screenshot}')
    if args.benchmark:
        print(f'{offscreen.renderer.description}, {width}x{height}')
        for name in ORDER:
            offscreen.renderer.set_quality(name)
            offscreen.draw(world, settings)
            offscreen.finish()
            start = time.perf_counter()
            for _ in range(90):
                world.advance(1 / 60)
                offscreen.draw(world, settings)
                offscreen.finish()
            each = (time.perf_counter() - start) / 90
            print(f'  {name:7} {each * 1000:6.1f} ms per frame  '
                  f'({1 / each:.0f} fps)')
    return 0


def main(argv=None):
    """Run the program and return its exit status."""
    args = parse_arguments(argv)

    from PySide6.QtGui import QSurfaceFormat
    from PySide6.QtWidgets import QApplication, QMessageBox

    from .render.offscreen import surface_format

    QSurfaceFormat.setDefaultFormat(surface_format())
    app = QApplication(sys.argv[:1])
    settings = Settings(species=args.species)
    if args.screenshot or args.benchmark:
        return _headless(args, settings)

    from .sim.world import World
    from .ui.window import MainWindow, SpiderView

    view = SpiderView(World(settings, seed=args.seed), settings, args.quality)
    window = MainWindow(view)
    if args.fullscreen:
        view.toggle_full_screen()
    else:
        window.show()
    status = app.exec()
    if view.error is not None:
        message = f'The 3D view could not start:\n\n{view.error}'
        print(message, file=sys.stderr)
        QMessageBox.critical(None, 'spider3d', message)
        return 1
    return status
