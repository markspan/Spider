"""Draws a frame.  Passes, in order:

1. **shadow map**: depth of all solid geometry seen from the sun;
2. **scene**: ground, solid surfaces, hair, then translucent wings, into a
   multisampled floating-point target whose alpha channel stores depth;
3. **depth of field**: a half-resolution gather blur;
4. **composite**: blur mix, tone mapping and output to the window.
"""
import numpy as np
from PySide6.QtOpenGL import QOpenGLVertexArrayObject

from ..model import materials, prey_model, scenery, spider_model
from ..model.primitives import BLOB_KINDS, Batch, furry
from ..view.camera import light_direction, light_matrix
from . import gl as G
from . import meshes
from .quality import PRESETS

GROUND_TEXTURE_SIZE = 2048
#: Hairs per mesh at full fur density.
HAIR_COUNTS = {'tube': 1500, 'carapace': 3800, 'abdomen': 11000, 'ball': 900}
SURFACE_LEVELS = {'ball': 3, 'abdomen': 4, 'carapace': 4, 'rock': 2}
HAIR_WIDTH = 0.026
EXPOSURE = 1.05


class Renderer:
    """Owns all GPU resources.  Needs a current OpenGL 3.3 core context."""

    def __init__(self, functions, quality='high'):
        """Compile shaders, build meshes and bake the ground textures.

        ``functions`` is the context's ``QOpenGLExtraFunctions``.
        """
        self.gl = gl = functions
        self.description = gl.glGetString(G.RENDERER_STRING)
        self.quality = PRESETS[quality]
        self._targets = None
        self._shadow = None

        shared = {
            'tube': ('tube.vert', 'surface.frag'),
            'blob': ('blob.vert', 'surface.frag'),
            'tube_shadow': ('tube.vert', 'shadow.frag'),
            'blob_shadow': ('blob.vert', 'shadow.frag'),
            'hair_tube': ('hair_tube.vert', 'hair.frag'),
            'hair_blob': ('hair_blob.vert', 'hair.frag'),
            'ground': ('ground.vert', 'ground.frag'),
            'bake': ('fullscreen.vert', 'bake.frag'),
            'dof': ('fullscreen.vert', 'dof.frag'),
            'composite': ('fullscreen.vert', 'composite.frag'),
        }
        self.programs = {key: G.Program(gl, *files)
                         for key, files in shared.items()}
        self.empty_vao = QOpenGLVertexArrayObject()
        self.empty_vao.create()
        self._build_meshes()
        self._build_scenery()
        self._bake_ground()

    # -- set-up -------------------------------------------------------------

    def _surface_mesh(self, kind):
        if kind == 'tube':
            vertices, indices = meshes.capsule()
            return G.Mesh(self.gl, vertices, (4,), indices)
        if kind == 'wing':
            vertices, indices = meshes.wing()
        else:
            vertices, indices = meshes.blob(kind, SURFACE_LEVELS[kind])
        return G.Mesh(self.gl, vertices, (3, 3), indices)

    def _build_meshes(self):
        self.surfaces = {kind: self._surface_mesh(kind)
                         for kind in ('tube',) + BLOB_KINDS}
        self.hairs = {}
        for kind, count in HAIR_COUNTS.items():
            if kind == 'tube':
                vertices, indices = meshes.tube_hairs(count)
                mesh = G.Mesh(self.gl, vertices, (3, 3, 2), indices)
            else:
                vertices, indices = meshes.blob_hairs(kind, count)
                mesh = G.Mesh(self.gl, vertices, (3, 3, 3, 2), indices)
            self.hairs[kind] = mesh

    def _build_scenery(self):
        arrays = scenery.build().arrays()
        self.scenery = {}
        for kind in ('tube', 'rock'):
            mesh = self._surface_mesh(kind)
            mesh.set_instances(arrays[kind])
            self.scenery[kind] = mesh

    def _bake_ground(self):
        size = GROUND_TEXTURE_SIZE
        self.ground_maps = []
        program = self.programs['bake']
        self.gl.glDisable(G.DEPTH_TEST)
        self.gl.glDisable(G.BLEND)
        maps = ((G.RGBA16F, size), (G.RGBA8, size), (G.RGBA8, 512))
        for index, (layout, size) in enumerate(maps):
            target = G.Target(self.gl, size, size, layout, wrap=G.REPEAT)
            target.bind()
            program.use()
            program.set('uPass', index)
            self._fullscreen()
            target.make_mipmaps()
            self.ground_maps.append(target)

    def set_quality(self, name):
        """Switch preset; targets are rebuilt on the next frame."""
        self.quality = PRESETS[name]
        self._targets = None
        self._shadow = None

    def _ensure_targets(self, width, height):
        q = self.quality
        if self._shadow is None:
            self._shadow = G.Target(self.gl, q.shadow_size, q.shadow_size,
                                    G.R32F, depth=True, filtering=G.NEAREST)
        w = max(int(width * q.render_scale), 8)
        h = max(int(height * q.render_scale), 8)
        if self._targets is None or self._targets[0].width != w \
                or self._targets[0].height != h:
            multisampled = G.Target(self.gl, w, h, samples=q.samples, depth=True)
            resolved = G.Target(self.gl, w, h)
            blurred = G.Target(self.gl, max(w // 2, 4), max(h // 2, 4))
            self._targets = (multisampled, resolved, blurred)
        return self._targets

    # -- per frame ------------------------------------------------------------

    def build_frame(self, world, settings):
        """Instance arrays and ground occluders for the current world state."""
        pose = world.spider.pose()
        batch = Batch()
        spider_model.build(batch, pose, settings)
        for insect in world.prey:
            prey_model.build(batch, insect.pose())
        scale = pose.size * settings.body_scale
        occluders = [(*pose.thorax.origin, 1.7 * scale),
                     (*pose.abdomen.origin, 2.1 * scale)]
        for joints in pose.legs:
            occluders.append((*joints[-1], 0.42 * pose.size))
            occluders.append((*joints[-2], 0.36 * pose.size))
        for insect in world.prey[:6]:
            p = insect.pose()
            occluders.append((*p.frame.origin, 0.55 * p.scale))
        return pose, batch.arrays(), np.array(occluders[:24], np.float32)

    def render(self, world, settings, camera, framebuffer, width, height):
        """Draw ``world`` into ``framebuffer`` (``width`` x ``height`` pixels)."""
        gl = self.gl
        scene, resolved, blurred = self._ensure_targets(width, height)
        pose, arrays, occluders = self.build_frame(world, settings)
        for kind, mesh in self.surfaces.items():
            mesh.set_instances(arrays[kind])
        for kind, mesh in self.hairs.items():
            mesh.set_instances(furry(kind, arrays[kind]))

        sun = light_direction(settings.sun_angle)
        centre = world.spider.position
        shadow_view = light_matrix(centre, 34.0 / max(settings.zoom, 0.8) + 6.0, sun)

        self._shadow_pass(shadow_view)
        self._scene_pass(scene, settings, camera, sun, shadow_view, occluders,
                         centre)
        scene.resolve_into(resolved)

        gl.glDisable(G.DEPTH_TEST)
        use_blur = self.quality.depth_of_field and settings.focus_blur > 0.01
        if use_blur:
            self._blur_pass(resolved, blurred, settings, camera, pose)

        gl.glBindFramebuffer(G.FRAMEBUFFER, framebuffer)
        gl.glViewport(0, 0, width, height)
        program = self.programs['composite']
        program.use()
        resolved.attach(0)
        blurred.attach(1)
        program.set('uScene', 0)
        program.set('uBlurred', 1)
        program.set('uUseBlur', int(use_blur))
        program.set('uTime', float(world.spider.clock))
        program.set('uAspect', float(width / max(height, 1)))
        program.set('uExposure', EXPOSURE)
        self._fullscreen()

    def _fullscreen(self):
        self.empty_vao.bind()
        self.gl.glDrawArrays(G.TRIANGLES, 0, 3)
        self.empty_vao.release()

    def _shadow_pass(self, shadow_view):
        gl = self.gl
        self._shadow.bind()
        gl.glEnable(G.DEPTH_TEST)
        gl.glDisable(G.BLEND)
        gl.glClearColor(1.0, 1.0, 1.0, 1.0)
        gl.glClear(G.COLOR_BUFFER_BIT | G.DEPTH_BUFFER_BIT)

        tube = self.programs['tube_shadow']
        tube.use()
        tube.set('uViewProj', shadow_view)
        self.surfaces['tube'].draw()
        self.scenery['tube'].draw()
        blob = self.programs['blob_shadow']
        blob.use()
        blob.set('uViewProj', shadow_view)
        for kind in BLOB_KINDS:
            self.surfaces[kind].draw()
        self.scenery['rock'].draw()

    def _bind_common(self, program, settings, camera, sun, shadow_view, table):
        program.use()
        program.set('uViewProj', camera.view_projection)
        program.set('uEye', camera.eye)
        program.set('uViewDir', -camera.view[2, :3])
        program.set('uSunDir', np.array(sun))
        program.set('uShadowMatrix', shadow_view)
        program.set('uShadowMap', 0)
        program.set('uShadowTexel', 1.0 / self.quality.shadow_size)
        program.set('uShadowTaps', self.quality.shadow_taps)
        for name, values in zip(('uBase', 'uAccent', 'uHairColour', 'uTip'), table):
            program.set_vec4_array(name, values)

    def _scene_pass(self, scene, settings, camera, sun, shadow_view, occluders,
                    centre):
        gl = self.gl
        table = materials.table(settings.species)
        scene.bind()
        gl.glEnable(G.DEPTH_TEST)
        gl.glDepthMask(True)
        # Alpha holds depth, so clear it to "far away".
        gl.glClearColor(0.05, 0.04, 0.03, camera.far)
        gl.glClear(G.COLOR_BUFFER_BIT | G.DEPTH_BUFFER_BIT)
        self._shadow.attach(0)

        # Solid objects first, so hidden ground pixels are never shaded.
        tube = self.programs['tube']
        self._bind_common(tube, settings, camera, sun, shadow_view, table)
        self.surfaces['tube'].draw()
        self.scenery['tube'].draw()
        blob = self.programs['blob']
        self._bind_common(blob, settings, camera, sun, shadow_view, table)
        for kind in BLOB_KINDS:
            if kind != 'wing':
                self.surfaces[kind].draw()
        self.scenery['rock'].draw()
        self._ground(settings, camera, sun, shadow_view, table, occluders)

        if settings.hairiness > 0.01:
            self._hair(settings, camera, sun, shadow_view, table, scene.height)

        # Wings last, blended; the alpha channel (depth) is left untouched.
        gl.glEnable(G.BLEND)
        gl.glBlendFunc(G.SRC_ALPHA, G.ONE_MINUS_SRC_ALPHA)
        gl.glColorMask(True, True, True, False)
        gl.glDepthMask(False)
        self._bind_common(blob, settings, camera, sun, shadow_view, table)
        self.surfaces['wing'].draw()
        gl.glDepthMask(True)
        gl.glColorMask(True, True, True, True)
        gl.glDisable(G.BLEND)

    def _ground(self, settings, camera, sun, shadow_view, table, occluders):
        program = self.programs['ground']
        self._bind_common(program, settings, camera, sun, shadow_view, table)
        for unit, name in enumerate(('uAlbedo', 'uNormalMap', 'uMacro'), 1):
            self.ground_maps[unit - 1].attach(unit)
            program.set(name, unit)
        program.set('uCentre', (float(camera.target[0]), float(camera.target[1])))
        program.set_vec4_array('uOccluders', occluders)
        program.set('uOccluderCount', len(occluders))
        # A circle around everything that can darken the ground nearby.
        middle = occluders[:, :2].mean(axis=0)
        reach = np.linalg.norm(occluders[:, :2] - middle, axis=1)
        program.set('uBodyBounds', (float(middle[0]), float(middle[1]),
                                    float((reach + occluders[:, 3] * 3.5).max())))
        self.empty_vao.bind()
        self.gl.glDrawArrays(G.TRIANGLE_STRIP, 0, 4)
        self.empty_vao.release()

    def _hair(self, settings, camera, sun, shadow_view, table, height):
        # World size of one pixel at unit distance.
        pixel = 2.0 / (camera.projection[1, 1] * height)
        # Fewer hairs are drawn wider, to keep the coat just as dense.
        width = HAIR_WIDTH * settings.size / max(self.quality.fur, 0.25) ** 0.5
        for key, kinds in (('hair_tube', ('tube',)),
                           ('hair_blob', ('carapace', 'abdomen', 'ball'))):
            program = self.programs[key]
            self._bind_common(program, settings, camera, sun, shadow_view, table)
            program.set('uHairWidth', float(width))
            program.set('uBristle', float(settings.hair_bristle))
            program.set('uPixelWorld', float(pixel))
            for kind in kinds:
                mesh = self.hairs[kind]
                hairs = int(HAIR_COUNTS[kind] * self.quality.fur)
                mesh.draw(hairs * meshes.INDICES_PER_HAIR)

    def _blur_pass(self, resolved, blurred, settings, camera, pose):
        blurred.bind()
        program = self.programs['dof']
        program.use()
        resolved.attach(0)
        program.set('uScene', 0)
        program.set('uTexel', (1.0 / resolved.width, 1.0 / resolved.height))
        focus = float(np.dot(np.array(pose.thorax.origin) - camera.eye,
                             -camera.view[2, :3]))
        scale = resolved.height / 1000.0
        program.set('uFocus', focus)
        program.set('uRange', 6.5 * pose.size)
        program.set('uStrength', float(230.0 * settings.focus_blur * scale))
        program.set('uMaxRadius', float(max(16.0 * settings.focus_blur * scale, 1.0)))
        self._fullscreen()
