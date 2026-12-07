"""ModernGL sphere renderer, with a direction-sampled sky and logarithmic depth."""
import math
from importlib.resources import files

import moderngl
import numpy as np

from ..data.catalog import BODIES, PARENT_INDICES, PRIMARY_LIGHT_INDEX
from ..theme import COLORS
from .appearance import POINT_COLORS, point_brightness
from .geometry import axial_rotation, cloud_offset, ring_mesh, sphere_mesh
from .scene import body_layout, distance_trail_limit, orbit_trail, trail_vertices
from .textures import load_texture


def shader(name):
    return files('solar_system_simulator').joinpath(f'rendering/{name}.glsl').read_text()


def rgb(color):
    return tuple(int(color[i:i+2], 16)/255 for i in (1, 3, 5))


MAX_SHADOW_OCCLUDERS = 64


def select_shadow_occluders(target, centers, radii, emissive, *, include_target=False,
                            limit=MAX_SHADOW_OCCLUDERS):
    """Choose the largest apparent non-emissive occluders without assuming catalog order."""
    centers = np.asarray(centers)
    radii = np.asarray(radii)
    emissive = np.asarray(emissive, dtype=bool)
    candidates = np.flatnonzero(~emissive)
    if not include_target:
        candidates = candidates[candidates != target]
    if len(candidates) <= limit:
        return candidates
    distances = np.linalg.norm(centers[candidates] - centers[target], axis=1)
    scores = radii[candidates] / np.maximum(distances, 1e-30)
    return candidates[np.argsort(scores)[-limit:][::-1]]


class SceneRenderer:
    def __init__(self, context):
        self.ctx = context
        self.resources = []
        try:
            self.body = self.own(context.program(vertex_shader=shader('sphere_vertex'), fragment_shader=shader('body')))
            self.atmosphere = self.own(context.program(
                vertex_shader=shader('sphere_vertex'), fragment_shader=shader('atmosphere')))
            self.background = self.own(context.program(vertex_shader=shader('background_vertex'), fragment_shader=shader('background')))
            self.trail = self.own(context.program(vertex_shader=shader('trail_vertex'), fragment_shader=shader('trail_fragment')))
            self.glow = self.own(context.program(vertex_shader=shader('quad'), fragment_shader=shader('glow')))
            self.sphere = self.mesh(self.body, sphere_mesh())
            atmosphere_vertices, atmosphere_indices = sphere_mesh()
            self.atmosphere_sphere = self.mesh(
                self.atmosphere, (atmosphere_vertices[:, :3].copy(), atmosphere_indices),
                textured=False)
            self.ring_meshes = {
                index: self.mesh(self.body, ring_mesh(
                    inner=body.rings.inner_radius, outer=body.rings.outer_radius))
                for index, body in enumerate(BODIES) if body.rings is not None
            }
            quad = np.array([[-1,-1], [1,-1], [-1,1], [-1,1], [1,-1], [1,1]], dtype='f4')
            buffer = self.own(context.buffer(quad.tobytes()))
            self.background_vao = self.own(context.simple_vertex_array(self.background, buffer, 'in_pos'))
            self.glow_vao = self.own(context.simple_vertex_array(self.glow, buffer, 'in_pos'))
            self.trail_buffer = self.own(context.buffer(reserve=1500*6*6*4, dynamic=True))
            self.trail_vao = self.own(context.vertex_array(self.trail,
                [(self.trail_buffer, '3f 2f 1f', 'in_pos', 'in_offset', 'in_age')]))
            surface_names = {body.texture for body in BODIES}
            auxiliary_names = {
                name for body in BODIES
                for name in (body.night_texture, body.cloud_texture)
                if name is not None
            }
            ring_names = {body.rings.texture for body in BODIES if body.rings is not None}
            self.textures = {
                name: self.own(load_texture(context, name, repeat_x=name not in ring_names))
                for name in sorted(surface_names | auxiliary_names | ring_names)
            }
            self.sky = self.own(load_texture(context, 'Sky', max_size=4096))
            self.body['surface_map'].value = 0
            self.body['night_map'].value = 1
            self.body['cloud_map'].value = 2
            self.body['ring_map'].value = 3
            self.background['sky_map'].value = 0
        except Exception:
            self.release()
            raise

    def own(self, resource):
        self.resources.append(resource)
        return resource

    def mesh(self, program, geometry, textured=True):
        vertices, indices = geometry
        vertex_buffer = self.own(self.ctx.buffer(vertices.tobytes()))
        index_buffer = self.own(self.ctx.buffer(indices.tobytes()))
        content = (vertex_buffer, '3f 2f', 'in_pos', 'in_uv') if textured else (
            vertex_buffer, '3f', 'in_pos')
        return self.own(self.ctx.vertex_array(program,
            [content], index_buffer=index_buffer))

    def release(self):
        for resource in reversed(self.resources):
            resource.release()
        self.resources.clear()

    def draw(self, camera, positions, width, height, *, physical=False, effects=True,
             stars=True, sky_brightness=.45, history=None, moon_history=None, visibility='enhanced', elapsed=0.,
             exposure=1., shadows=True, trail_length=800):
        ctx = self.ctx
        ctx.fbo.depth_mask = True
        ctx.clear(*rgb(COLORS['space']), 1., depth=1.)
        ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
        ctx.enable(moderngl.BLEND)
        # Blend translucency inside the scene while preserving its opaque Qt backing.
        # Applying the RGB source factor to alpha would punch holes in the widget.
        ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA,
                          moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA)
        right, up, back = camera.basis
        tangent = math.tan(camera.fov/2)
        field = (tangent*width/height, tangent)
        bg = self.background
        bg['camera_right'].value = tuple(right)
        bg['camera_up'].value = tuple(up)
        bg['camera_back'].value = tuple(back)
        bg['field_of_view'].value = field
        bg['background_color'].value = rgb(COLORS['space'])
        bg['stars'].value = stars
        bg['brightness'].value = sky_brightness
        bg['exposure'].value = exposure
        self.sky.use(0)
        self.background_vao.render()
        if positions is None:
            return
        layout = body_layout(camera, positions, width, height,
                             physical or visibility == 'realistic')
        brightness = point_brightness(positions, camera.eye, enhanced=visibility == 'enhanced')
        centers = camera.to_view(positions)/camera.distance
        far = max(100., float(np.linalg.norm(centers, axis=1).max())*2 + 2)
        for samples in (history, moon_history):
            if samples is not None and len(samples):
                far = max(far, float(np.linalg.norm(samples-camera.center, axis=-1).max())/camera.distance*2 + 2)
        log_far = math.log2(1 + far)
        focal = (1/field[0], 1/field[1])
        program = self.body
        program['focal'].value = focal
        program['log_far'].value = log_far
        program['effects'].value = effects
        program['shadows'].value = shadows
        program['exposure'].value = exposure
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.depth_func = '<='

        physical_radii = np.array([body.radius for body in BODIES])/camera.distance
        emissive = np.array([body.emissive for body in BODIES])

        def shadow_uniforms(destination, index, include_target=False):
            occluders = select_shadow_occluders(
                index, centers, physical_radii, emissive,
                include_target=include_target)
            values = np.zeros((MAX_SHADOW_OCCLUDERS, 4), dtype='f4')
            values[:len(occluders), :3] = centers[occluders]
            values[:len(occluders), 3] = physical_radii[occluders]
            destination['sun_center'].value = tuple(centers[PRIMARY_LIGHT_INDEX])
            destination['sun_radius'].value = float(physical_radii[PRIMARY_LIGHT_INDEX])
            destination['occluder_count'].value = len(occluders)
            destination['occluders'].write(values.tobytes())

        def bind_body_textures(body, surface_name):
            self.textures[surface_name].use(0)
            self.textures[body.night_texture or surface_name].use(1)
            self.textures[body.cloud_texture or surface_name].use(2)
            ring_name = body.rings.texture if body.rings is not None else surface_name
            self.textures[ring_name].use(3)

        def body_uniforms(index, is_ring=False):
            body = BODIES[index]
            rotation = axial_rotation(body, elapsed)
            program['center'].value = tuple(centers[index])
            program['radius'].value = float(layout.world_radii[index]/camera.distance)
            program['rotation'].write((camera.view_rotation @ rotation).T.astype('f4').tobytes())
            light = positions[PRIMARY_LIGHT_INDEX] - positions[index]
            length = np.linalg.norm(light)
            light = light/length if length else np.array([0., 0., 1.])
            program['light_dir'].value = tuple(camera.view_rotation @ light)
            program['light_local'].value = tuple(rotation.T @ light)
            program['is_ring'].value = is_ring
            program['emissive'].value = bool(body.emissive and not is_ring)
            program['has_clouds'].value = bool(body.cloud_texture and not is_ring)
            program['has_night_map'].value = bool(body.night_texture and not is_ring)
            program['has_ring_shadow'].value = bool(body.rings and not is_ring)
            program['has_ocean_specular'].value = bool(body.ocean_specular and not is_ring)
            program['has_surface_rim'].value = bool(body.surface_rim and not is_ring)
            program['surface_rim'].value = body.surface_rim or (0., 0., 0.)
            ring = body.rings
            program['ring_radii'].value = (
                (ring.inner_radius, ring.outer_radius) if ring is not None else (0., 0.))
            program['ring_opacity'].value = ring.opacity if ring is not None else 1.
            program['ring_shadow_strength'].value = (
                ring.shadow_strength if ring is not None else 0.)
            program['cloud_offset'].value = cloud_offset(body, elapsed)
            program['opacity'].value = float(1 - layout.point_weights[index])
            shadow_uniforms(program, index, include_target=is_ring)
            bind_body_textures(body, ring.texture if is_ring else body.texture)

        for index in range(len(BODIES)):
            if layout.point_weights[index] >= 1:
                continue
            if centers[index, 2] + layout.world_radii[index]/camera.distance <= 0:
                continue
            body_uniforms(index)
            self.sphere.render()
        ctx.fbo.depth_mask = False
        if effects:
            atmosphere = self.atmosphere
            atmosphere['focal'].value = focal
            atmosphere['log_far'].value = log_far
            atmosphere['exposure'].value = exposure
            atmosphere['shadows'].value = shadows
            for index, body in enumerate(BODIES):
                if body.atmosphere is None:
                    continue
                opacity = float(1 - layout.point_weights[index])
                if not opacity or not layout.visible[index]:
                    continue
                shell = body.atmosphere
                rotation = axial_rotation(body, elapsed)
                atmosphere['center'].value = tuple(centers[index])
                atmosphere['radius'].value = float(
                    layout.world_radii[index] / camera.distance * shell.radius_scale)
                atmosphere['rotation'].write(
                    (camera.view_rotation @ rotation).T.astype('f4').tobytes())
                atmosphere['is_ring'].value = False
                light = positions[PRIMARY_LIGHT_INDEX] - positions[index]
                length = np.linalg.norm(light)
                light = light/length if length else np.array([0., 0., 1.])
                atmosphere['light_dir'].value = tuple(camera.view_rotation @ light)
                atmosphere['atmosphere_color'].value = rgb(shell.color)
                atmosphere['strength'].value = shell.strength
                atmosphere['opacity'].value = opacity
                shadow_uniforms(atmosphere, index)
                self.atmosphere_sphere.render()
        if any(samples is not None and len(samples) >= 2 for samples in (history, moon_history)):
            self.trail['viewport'].value = (width, height)
            self.trail['focal'].value = focal
            self.trail['log_far'].value = log_far
            self.trail['exposure'].value = exposure
            for index, body in enumerate(BODIES):
                samples = moon_history if body.category == 'moon' and moon_history is not None else history
                if samples is None or len(samples) < 2:
                    continue
                path = samples[:, index]
                parent = PARENT_INDICES[index]
                if parent is not None:
                    distance = np.linalg.norm(positions[index] - positions[parent])
                    count = distance_trail_limit(distance, trail_length)
                    if body.category == 'moon':
                        count = trail_length
                        # Carry historical lunar positions with the parent's current position.
                        path = path - samples[:, parent] + positions[parent]
                        parent_centers = np.broadcast_to(positions[parent], path.shape)
                        path = orbit_trail(path[-count:], parent_centers[-count:])
                    else:
                        path = orbit_trail(path[-count:], samples[-count:, parent])
                else:
                    path = path[-trail_length:]
                vertices = trail_vertices(camera, path, width, height)
                if not len(vertices):
                    continue
                self.trail_buffer.write(vertices.tobytes())
                self.trail['color'].value = rgb(body.color)
                self.trail_vao.render(vertices=len(vertices))
        if effects:
            for index, rings in self.ring_meshes.items():
                body_uniforms(index, is_ring=True)
                rings.render()
        self.glow['viewport'].value = (width, height)
        self.glow['log_far'].value = log_far
        self.glow['effects'].value = effects
        self.glow['exposure'].value = exposure
        # Composite distant points back-to-front, with depth testing against the
        # resolved bodies. The point pass also runs with decorative effects off.
        for index in np.argsort(layout.depths)[::-1]:
            weight = float(layout.point_weights[index])
            body = BODIES[index]
            if not layout.visible[index] or (weight == 0 and (not body.emissive or not effects)):
                continue
            self.glow['center'].value = tuple(layout.points[index])
            self.glow['extent'].value = float(max(layout.disc_radii[index]*3.5,
                                                  layout.light_radii[index]*4))
            depth = centers[index, 2]
            if weight > 0:
                depth -= layout.world_radii[index]/camera.distance
            self.glow['sun_depth'].value = float(max(depth, 1e-8))
            self.glow['light_color'].value = rgb(POINT_COLORS[index])
            self.glow['point_weight'].value = weight
            self.glow['core_radius'].value = float(layout.light_radii[index])
            self.glow['is_sun'].value = body.emissive
            self.glow['brightness'].value = float(brightness[index])
            self.glow_vao.render()
        ctx.fbo.depth_mask = True
