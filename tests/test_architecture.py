"""Keeps the layering and the documentation promises true."""
import ast
import sys

import pytest

from conftest import ROOT

PACKAGE = ROOT / 'spider3d'
SOURCES = sorted(PACKAGE.rglob('*.py'))

#: Third-party packages each layer may import.
ALLOWED = {
    'config': set(),
    'sim': set(),
    'model': {'numpy'},
    'view': {'numpy'},
    'render': {'numpy', 'PySide6', 'shiboken6'},
    'ui': {'PySide6'},
}
#: Sibling layers each layer may import.
MAY_USE = {
    'config': set(),
    'sim': {'sim'},
    'model': {'model', 'sim', 'view'},
    'view': {'view', 'sim'},
    'render': {'render', 'model', 'view', 'sim', 'config'},
    'ui': {'ui', 'render', 'view', 'sim', 'config'},
}


def _layer(path):
    parts = path.relative_to(PACKAGE).parts
    return parts[0] if len(parts) > 1 else path.stem


def _imports(path):
    """Yield ``(third_party_name or None, internal_layer or None)``."""
    package = list(path.relative_to(ROOT).parts[:-1])
    for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split('.')[0], None
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                yield node.module.split('.')[0], None
                continue
            base = package[:len(package) - node.level + 1]
            target = base + (node.module.split('.') if node.module else [])
            if len(target) > 1:
                yield None, target[1]
            else:
                for alias in node.names:
                    yield None, alias.name


@pytest.mark.parametrize('path', [p for p in SOURCES if _layer(p) in ALLOWED],
                         ids=lambda p: str(p.relative_to(PACKAGE)))
def test_layering(path):
    layer = _layer(path)
    for external, internal in _imports(path):
        if internal:
            assert internal in MAY_USE[layer], f'{layer} imports {internal}'
        elif external not in sys.stdlib_module_names:
            assert external in ALLOWED[layer], f'{layer} imports {external}'


def _undocumented(path):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    if not ast.get_docstring(tree):
        yield 'module'
    for node in tree.body:
        if not isinstance(node, (ast.ClassDef, ast.FunctionDef)):
            continue
        if node.name.startswith('_'):
            continue
        if not ast.get_docstring(node):
            yield node.name
        if isinstance(node, ast.ClassDef):
            for member in node.body:
                if (isinstance(member, ast.FunctionDef)
                        and (member.name == '__init__'
                             or not member.name.startswith('_'))
                        and not ast.get_docstring(member)):
                    yield f'{node.name}.{member.name}'


@pytest.mark.parametrize('path', SOURCES,
                         ids=lambda p: str(p.relative_to(PACKAGE)))
def test_public_code_is_documented(path):
    assert list(_undocumented(path)) == []


def test_every_shader_starts_with_a_description():
    for path in (PACKAGE / 'render' / 'shaders').iterdir():
        lines = path.read_text(encoding='utf-8').splitlines()
        first = lines[1] if lines[0].startswith('#version') else lines[0]
        assert first.startswith('//'), path.name
