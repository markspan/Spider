"""Geometry, camera, picking, quality control and input handling."""
import numpy as np
import pytest

from conftest import simulate
from spider3d.config import SPECIES
from spider3d.model import materials, prey_model, scenery, spider_model
from spider3d.model.primitives import KINDS, Batch, furry
from spider3d.render import meshes
from spider3d.render.quality import ORDER, PRESETS, AutoQuality
from spider3d.sim.prey import KINDS as PREY_KINDS
from spider3d.sim.spider import Mode
from spider3d.view.camera import Camera, light_direction
from spider3d.view.picking import pick


def test_spider_and_insects_produce_valid_instances(world):
    for i, kind in enumerate(PREY_KINDS):
        world.add_prey((30.0 + 3 * i, 20.0, 0.0), kind)
    batch = Batch()
    spider_model.build(batch, world.spider.pose(), world.settings)
    for insect in world.prey:
        prey_model.build(batch, insect.pose())
    arrays = batch.arrays()
    assert set(arrays) == set(KINDS)
    for array in arrays.values():
        assert array.shape[1] == 16 and array.dtype == np.float32
        assert np.isfinite(array).all()
    assert len(furry('tube', arrays['tube'])) >= 8 * 6
    assert len(arrays['abdomen']) == len(arrays['carapace']) == 1
    assert len(arrays['wing']) == 2 + 4          # fly and moth


def test_scenery_is_reproducible():
    first, second = scenery.build(3).arrays(), scenery.build(3).arrays()
    assert all(np.array_equal(first[k], second[k]) for k in KINDS)


@pytest.mark.parametrize('species', SPECIES)
def test_every_species_has_a_material_table(species):
    for array in materials.table(species):
        assert array.shape == (materials.MATERIAL_SLOTS, 4)
        assert np.isfinite(array).all()


@pytest.mark.parametrize('kind', meshes.DEFORMS)
def test_blob_meshes_have_outward_unit_normals(kind):
    vertices, indices = meshes.blob(kind, 2)
    points, normals = vertices[:, :3], vertices[:, 3:]
    assert indices.max() < len(vertices)
    assert np.allclose(np.linalg.norm(normals, axis=1), 1.0, atol=1e-4)
    assert (np.sum(points * normals, axis=1) > 0).mean() > 0.97


def test_other_meshes_have_valid_indices():
    for vertices, indices in (meshes.capsule(), meshes.wing(),
                              meshes.tube_hairs(50),
                              meshes.blob_hairs('abdomen', 50)):
        assert indices.max() == len(vertices) - 1
        assert np.isfinite(vertices).all()


def test_hair_meshes_can_be_truncated_per_hair():
    _, indices = meshes.tube_hairs(10)
    first_three = indices[:3 * meshes.INDICES_PER_HAIR]
    assert first_three.max() == 3 * 5 - 1


@pytest.mark.parametrize('tilt', (0.0, 38.0, 68.0))
def test_ground_point_inverts_projection(tilt):
    camera = Camera()
    camera.update(tilt, 1.3, 1.6, (4.0, -3.0, 0.0))
    for ndc in ((0.0, 0.0), (0.7, 0.6), (-0.9, -0.8)):
        point = camera.ground_point(*ndc, height=1.5)
        x, y, _ = camera.project(point)
        assert np.allclose((x, y), ndc, atol=1e-6)


def test_positive_sun_angle_casts_shadows_right_and_down():
    sun = light_direction(0.7)
    assert sun.x < 0 < sun.y and sun.z > 0


def _aim(camera, point):
    return camera.ray(*camera.project(point)[:2])


def test_picking_finds_body_leg_and_nothing(world):
    pose = world.spider.pose()
    camera = Camera()
    camera.update(10.0, 1.5, 1.6)
    assert pick(*_aim(camera, pose.abdomen.origin), pose) == ('body', None)
    for index, joints in enumerate(pose.legs):
        hit = pick(*_aim(camera, joints[-2]), pose)
        assert hit is not None and hit[0] == 'leg', index
    assert pick(*camera.ray(0.98, 0.98), pose) is None


def test_auto_quality_only_steps_down():
    auto = AutoQuality('ultra', patience=1.0)
    changes = [c for c in (auto.frame(1 / 20) for _ in range(400)) if c]
    assert changes == list(reversed(ORDER))[1:]
    assert all(auto.frame(1 / 144) is None for _ in range(1000))


def test_presets_are_ordered_by_cost():
    fur = [PRESETS[name].fur for name in ORDER]
    assert fur == sorted(fur)


@pytest.fixture
def controller(world):
    """A controller looking straight at the world."""
    Qt = pytest.importorskip('PySide6.QtCore').Qt
    from spider3d.ui.controls import Controller

    camera = Camera()
    return Controller(world, world.settings, camera), Qt


def test_latest_arrow_key_wins_and_releasing_restores(controller):
    control, Qt = controller
    keys = control.world.spider.controls
    control.key_down(Qt.Key.Key_Left)
    control.key_down(Qt.Key.Key_Right)
    assert keys.turn == -1
    control.key_up(Qt.Key.Key_Right)
    assert keys.turn == 1
    control.release_all()
    assert keys.turn == keys.forward == 0


def test_space_adds_prey_or_jumps(controller):
    control, Qt = controller
    control.key_down(Qt.Key.Key_Space)
    assert len(control.world.prey) == 1
    control.world.prey.clear()
    control.settings.user_control = True
    simulate(control.world, 1.5)
    control.key_down(Qt.Key.Key_Space)
    assert control.world.spider.mode == Mode.CROUCHING
    control.key_up(Qt.Key.Key_Space)
    assert control.world.spider.mode == Mode.LEAPING


def test_grabbing_the_body_does_not_make_it_jump(controller):
    control, _ = controller
    spider = control.world.spider
    pose = spider.pose()
    ndc = control.camera.project(pose.abdomen.origin)[:2]
    before = spider.position
    assert control.press(ndc) == 'body'
    simulate(control.world, 0.5)
    assert (spider.position - before).length() < 0.6
    control.release()
    assert control.grabbed is None
