"""Thin wrappers over PySide6's OpenGL classes: shaders, meshes and targets."""
import re
from pathlib import Path

import numpy as np
from PySide6.QtGui import QMatrix4x4, QVector2D, QVector3D
from PySide6.QtOpenGL import (QOpenGLBuffer, QOpenGLFramebufferObject,
                              QOpenGLFramebufferObjectFormat, QOpenGLShader,
                              QOpenGLShaderProgram, QOpenGLVertexArrayObject)
from shiboken6 import VoidPtr

SHADER_DIR = Path(__file__).with_name('shaders')

# OpenGL enumerants used by the renderer.
TRIANGLES = 0x0004
TRIANGLE_STRIP = 0x0005
FLOAT = 0x1406
UNSIGNED_INT = 0x1405
DEPTH_BUFFER_BIT = 0x0100
COLOR_BUFFER_BIT = 0x4000
DEPTH_TEST = 0x0B71
BLEND = 0x0BE2
SRC_ALPHA = 0x0302
ONE_MINUS_SRC_ALPHA = 0x0303
FRAMEBUFFER = 0x8D40
TEXTURE_2D = 0x0DE1
TEXTURE0 = 0x84C0
TEXTURE_MIN_FILTER = 0x2801
TEXTURE_MAG_FILTER = 0x2800
TEXTURE_WRAP_S = 0x2802
TEXTURE_WRAP_T = 0x2803
TEXTURE_MAX_ANISOTROPY = 0x84FE
NEAREST = 0x2600
LINEAR = 0x2601
LINEAR_MIPMAP_LINEAR = 0x2703
REPEAT = 0x2901
CLAMP_TO_EDGE = 0x812F
RGBA8 = 0x8058
RGBA16F = 0x881A
R32F = 0x822E
RENDERER_STRING = 0x1F01


class GLError(RuntimeError):
    """Raised when OpenGL cannot provide something the renderer needs."""


def shader_source(name):
    """Read a shader file, expanding ``#include "file"`` lines."""
    text = (SHADER_DIR / name).read_text(encoding='utf-8')
    return re.sub(r'#include "([^"]+)"',
                  lambda match: shader_source(match.group(1)), text)


class Program:
    """A linked vertex + fragment shader pair."""

    def __init__(self, gl, vertex, fragment):
        """Compile and link the two named shader files."""
        self.gl = gl
        self.name = f'{vertex} + {fragment}'
        self.program = QOpenGLShaderProgram()
        for stage, name in ((QOpenGLShader.ShaderTypeBit.Vertex, vertex),
                            (QOpenGLShader.ShaderTypeBit.Fragment, fragment)):
            if not self.program.addShaderFromSourceCode(stage, shader_source(name)):
                raise GLError(f'{name} does not compile:\n{self.program.log()}')
        if not self.program.link():
            raise GLError(f'{self.name} does not link:\n{self.program.log()}')
        self._locations = {}

    def use(self):
        """Make this the active program."""
        self.program.bind()

    def _location(self, name):
        if name not in self._locations:
            self._locations[name] = self.program.uniformLocation(name)
        return self._locations[name]

    def set(self, name, value):
        """Set a uniform from an int, float, 2/3-vector or 4 x 4 array.

        Unknown (optimised away) uniforms are ignored.
        """
        location = self._location(name)
        if location < 0:
            return
        if isinstance(value, (bool, int)):
            self.gl.glUniform1i(location, int(value))
        elif isinstance(value, float):
            self.gl.glUniform1f(location, value)
        else:
            array = np.asarray(value, dtype=float)
            if array.shape == (4, 4):
                self.program.setUniformValue(
                    location, QMatrix4x4(*array.ravel().tolist()))
            elif array.shape == (3,):
                self.program.setUniformValue(location, QVector3D(*array.tolist()))
            elif array.shape == (2,):
                self.program.setUniformValue(location, QVector2D(*array.tolist()))
            else:
                raise TypeError(f'unsupported uniform shape {array.shape}')

    def set_vec4_array(self, name, array):
        """Set a ``vec4 name[n]`` uniform from an ``(n, 4)`` array."""
        location = self._location(name)
        if location >= 0 and len(array):
            self.gl.glUniform4fv(location, len(array),
                                 np.ravel(array).astype(float).tolist())


class Mesh:
    """An indexed mesh drawn many times with per-instance attributes.

    Per-instance data is sixteen floats exposed as ``vec4`` attributes 4-7.
    """

    def __init__(self, gl, vertices, layout, indices):
        """``layout`` lists the component count of attributes 0, 1, 2, ..."""
        self.gl = gl
        self.index_count = len(indices)
        self.instances = 0
        self._capacity = 0
        self.vao = QOpenGLVertexArrayObject()
        if not self.vao.create():
            raise GLError('cannot create a vertex array object')
        self.vao.bind()

        self.vertex_buffer = self._buffer(QOpenGLBuffer.Type.VertexBuffer, vertices)
        stride = sum(layout) * 4
        offset = 0
        for location, count in enumerate(layout):
            gl.glEnableVertexAttribArray(location)
            gl.glVertexAttribPointer(location, count, FLOAT, 0, stride,
                                     VoidPtr(offset))
            offset += count * 4
        self.index_buffer = self._buffer(QOpenGLBuffer.Type.IndexBuffer, indices)

        self.instance_buffer = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        self.instance_buffer.create()
        self.instance_buffer.setUsagePattern(
            QOpenGLBuffer.UsagePattern.DynamicDraw)
        self.instance_buffer.bind()
        for k in range(4):
            gl.glEnableVertexAttribArray(4 + k)
            gl.glVertexAttribPointer(4 + k, 4, FLOAT, 0, 64, VoidPtr(16 * k))
            gl.glVertexAttribDivisor(4 + k, 1)
        self.vao.release()

    @staticmethod
    def _buffer(kind, array):
        buffer = QOpenGLBuffer(kind)
        buffer.create()
        buffer.bind()
        data = np.ascontiguousarray(array).tobytes()
        buffer.allocate(data, len(data))
        return buffer

    def set_instances(self, array):
        """Upload an ``(n, 16)`` float32 instance array."""
        self.instances = len(array)
        if not self.instances:
            return
        data = np.ascontiguousarray(array, np.float32).tobytes()
        self.instance_buffer.bind()
        if len(data) > self._capacity:
            self._capacity = len(data) * 2
            self.instance_buffer.allocate(self._capacity)
        self.instance_buffer.write(0, data, len(data))
        self.instance_buffer.release()

    def draw(self, index_count=None):
        """Draw all instances, optionally using only the first indices."""
        if not self.instances:
            return
        self.vao.bind()
        count = self.index_count if index_count is None else index_count
        self.gl.glDrawElementsInstanced(TRIANGLES, count, UNSIGNED_INT,
                                        VoidPtr(0), self.instances)
        self.vao.release()


class Target:
    """An off-screen framebuffer with one colour texture."""

    def __init__(self, gl, width, height, internal_format=RGBA16F, samples=0,
                 depth=False, filtering=LINEAR, wrap=CLAMP_TO_EDGE):
        """Allocate the framebuffer (multisampled ones cannot be sampled)."""
        self.gl = gl
        self.width, self.height = width, height
        layout = QOpenGLFramebufferObjectFormat()
        layout.setInternalTextureFormat(internal_format)
        if samples:
            layout.setSamples(samples)
        if depth:
            layout.setAttachment(QOpenGLFramebufferObject.Attachment.Depth)
        self.fbo = QOpenGLFramebufferObject(width, height, layout)
        if not self.fbo.isValid():
            raise GLError(f'cannot create a {width}x{height} framebuffer')
        self.samples = samples
        if not samples:
            gl.glBindTexture(TEXTURE_2D, self.fbo.texture())
            gl.glTexParameteri(TEXTURE_2D, TEXTURE_MIN_FILTER, filtering)
            gl.glTexParameteri(TEXTURE_2D, TEXTURE_MAG_FILTER, filtering)
            gl.glTexParameteri(TEXTURE_2D, TEXTURE_WRAP_S, wrap)
            gl.glTexParameteri(TEXTURE_2D, TEXTURE_WRAP_T, wrap)

    def bind(self):
        """Render into this target."""
        self.fbo.bind()
        self.gl.glViewport(0, 0, self.width, self.height)

    def attach(self, unit):
        """Bind the colour texture to texture ``unit``."""
        self.gl.glActiveTexture(TEXTURE0 + unit)
        self.gl.glBindTexture(TEXTURE_2D, self.fbo.texture())
        self.gl.glActiveTexture(TEXTURE0)

    def resolve_into(self, other):
        """Copy (and, if multisampled, resolve) the colour into ``other``."""
        QOpenGLFramebufferObject.blitFramebuffer(other.fbo, self.fbo,
                                                 COLOR_BUFFER_BIT, NEAREST)

    def make_mipmaps(self):
        """Generate mipmaps with trilinear, anisotropic filtering."""
        self.gl.glBindTexture(TEXTURE_2D, self.fbo.texture())
        self.gl.glGenerateMipmap(TEXTURE_2D)
        self.gl.glTexParameteri(TEXTURE_2D, TEXTURE_MIN_FILTER,
                                LINEAR_MIPMAP_LINEAR)
        self.gl.glTexParameterf(TEXTURE_2D, TEXTURE_MAX_ANISOTROPY, 4.0)
