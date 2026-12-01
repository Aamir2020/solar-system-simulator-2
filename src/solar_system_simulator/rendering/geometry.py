"""Meshes and deterministic body orientation from elapsed simulation time."""
import numpy as np

from ..data.catalog import BODIES, DAY


def sphere_mesh(longitudes=128, latitudes=64):
    u, v = np.meshgrid(np.linspace(0, 1, longitudes + 1), np.linspace(0, 1, latitudes + 1))
    longitude, latitude = 2*np.pi*(u - .5), np.pi*v
    points = np.stack((np.sin(latitude)*np.cos(longitude),
                       np.sin(latitude)*np.sin(longitude), np.cos(latitude)), axis=-1)
    vertices = np.concatenate((points, u[..., None], v[..., None]), axis=-1).reshape(-1, 5)
    a = (np.arange(latitudes)[:, None]*(longitudes + 1) + np.arange(longitudes)).ravel()
    b = a + longitudes + 1
    indices = np.column_stack((a, b, a+1, a+1, b, b+1)).ravel()
    return vertices.astype('f4'), indices.astype('u4')


def ring_mesh(segments=256, inner=1.24, outer=2.32):
    vertices = []
    for angle in np.linspace(0, 2*np.pi, segments + 1):
        for radius, u in ((inner, 0.), (outer, 1.)):
            vertices.append([radius*np.cos(angle), radius*np.sin(angle), 0., u, .5])
    a = np.arange(segments)*2
    indices = np.column_stack((a, a+1, a+2, a+2, a+1, a+3)).ravel()
    return np.array(vertices, dtype='f4'), indices.astype('u4')


def axial_rotation(body, elapsed=0.):
    """Return illustrative axis tilt plus physical sidereal spin at ``elapsed``."""
    if isinstance(body, (int, np.integer)):
        body = BODIES[body]
    tilt = np.radians(body.axial_tilt_degrees)
    period = abs(body.rotation_days) * DAY
    angle = np.remainder(2*np.pi*elapsed/period, 2*np.pi)
    ct, st = np.cos(tilt), np.sin(tilt)
    ca, sa = np.cos(angle), np.sin(angle)
    tilt_rotation = np.array([[1, 0, 0], [0, ct, st], [0, -st, ct]])
    spin_rotation = np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]])
    return tilt_rotation @ spin_rotation


def cloud_offset(body, elapsed):
    """Return a body's cloud-map drift relative to its surface."""
    if body.cloud_rotation_days is None:
        return 0.
    surface_period = abs(body.rotation_days) * DAY
    cloud_period = abs(body.cloud_rotation_days) * DAY
    return float(np.remainder(elapsed/cloud_period - elapsed/surface_period, 1.))
