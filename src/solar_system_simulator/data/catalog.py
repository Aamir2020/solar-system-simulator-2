"""Physical, NASA, and rendering metadata for every simulated body."""
from dataclasses import dataclass

AU = 149_597_870_700.0
DAY = 86_400.0


@dataclass(frozen=True)
class Atmosphere:
    color: str
    radius_scale: float
    strength: float


@dataclass(frozen=True)
class RingSystem:
    texture: str
    inner_radius: float
    outer_radius: float
    opacity: float = .92
    shadow_strength: float = .88


@dataclass(frozen=True)
class Body:
    name: str
    category: str
    parent: str | None
    horizons_id: int
    mass: float
    radius: float
    color: str
    texture: str
    point_color: str
    point_radius: float
    display_size: float
    geometric_albedo: float
    rotation_days: float
    axial_tilt_degrees: float
    emissive: bool = False
    photometric_reference: bool = False
    atmosphere: Atmosphere | None = None
    night_texture: str | None = None
    cloud_texture: str | None = None
    cloud_rotation_days: float | None = None
    ocean_specular: bool = False
    surface_rim: tuple[float, float, float] | None = None
    rings: RingSystem | None = None


# Rotation periods and axial tilts use NASA/JPL values. Negative rotation periods
# retain the published retrograde convention; the high obliquity supplies the
# corresponding visual direction in the illustrative axis model.
BODIES = (
    Body("Sun", "star", None, 10, 1.989e30, 696_340_000, "#ffd393", "Sun",
         "#ffffff", 3., 18., 0., 25.38, 7.25, emissive=True),
    Body("Mercury", "planet", "Sun", 199, 3.302e23, 2_439_700, "#b0a89e", "Mercury",
         "#e5ded4", .85, 4., .106, 58.6462, .03),
    Body("Venus", "planet", "Sun", 299, 4.869e24, 6_051_800, "#dfbd83", "Venus",
         "#fff6e5", 1.3, 6., .65, -243.018, 177.4,
         atmosphere=Atmosphere("#e6c98f", 1.035, .42)),
    Body("Earth", "planet", "Sun", 399, 5.972e24, 6_371_000, "#63bad4", "Earth",
         "#b8d9ff", 1.05, 6.5, .367, .99726968, 23.4,
         photometric_reference=True, atmosphere=Atmosphere("#5aafff", 1.030, .58),
         night_texture="Earth night", cloud_texture="Earth clouds",
         cloud_rotation_days=abs(.99726968) * .96, ocean_specular=True,
         surface_rim=(.025, .09, .22)),
    Body("Mars", "planet", "Sun", 499, 6.417e23, 3_389_500, "#d38464", "Mars",
         "#f0ad83", 1., 5., .15, 1.02595676, 25.2,
         atmosphere=Atmosphere("#d98b62", 1.018, .16)),
    Body("Jupiter", "planet", "Sun", 599, 1.898e27, 69_911_000, "#d4b293", "Jupiter",
         "#f4e9cf", 1.2, 11., .52, .41354, 3.1),
    Body("Saturn", "planet", "Sun", 699, 5.683e26, 58_232_000, "#e4ce99", "Saturn",
         "#eee0b9", 1., 10., .47, .44401, 26.7,
         rings=RingSystem("Saturn rings", 1.24, 2.32)),
    Body("Uranus", "planet", "Sun", 799, 8.681e25, 25_362_000, "#9cdae0", "Uranus",
         "#bcdcd6", .8, 8., .51, -.71833, 97.8),
    Body("Neptune", "planet", "Sun", 899, 1.04e26, 24_622_000, "#688de1", "Neptune",
         "#b4d4d7", .8, 8., .41, .67125, 28.3),
    # NASA Moon fact sheet; axis orientation remains illustrative like the planets.
    Body("Moon", "moon", "Earth", 301, 7.346e22, 1_737_400, "#bdbbb7", "Moon",
         "#dedbd5", .7, 2., .12, 655.720/24, 1.54),
    # JPL SBDB: GM converted to mass using the simulation's gravitational constant.
    Body("Ceres", "dwarf planet", "Sun", 2000001, 62.6284e9/6.67430e-11,
         469_700, "#a9a39b", "Ceres", "#ded9cf", .6, 1.5, .090, 9.074170/24, 4.),
    # NASA Pluto/Charon fact sheet; axes remain illustrative.
    Body("Pluto", "dwarf planet", "Sun", 999, 1.303e22, 1_188_000,
         "#cbb9a3", "Pluto", "#eadbca", .65, 2., .52, -153.2928/24, 119.51),
    Body("Charon", "moon", "Pluto", 901, 1.586e21, 606_000,
         "#aaa6a3", "Charon", "#dedbd8", .6, 1.5, .42, -6.3872, 119.51),
    # JPL satellite GM/radii; NASA Jovian fact sheet albedos and orbital periods.
    # Synchronous periods, with illustrative axes aligned to Jupiter's tilt.
    Body("Io", "moon", "Jupiter", 501, 5959.91547e9/6.67430e-11, 1_821_490,
         "#d6c477", "Io", "#f1dfae", .7, 2., .62, 1.769138, 3.1),
    Body("Europa", "moon", "Jupiter", 502, 3202.71210e9/6.67430e-11, 1_560_800,
         "#c9b99e", "Europa", "#eee1cf", .7, 2., .68, 3.551181, 3.1),
    Body("Ganymede", "moon", "Jupiter", 503, 9887.83275e9/6.67430e-11, 2_631_200,
         "#a49784", "Ganymede", "#d5cbb9", .75, 2.5, .44, 7.154553, 3.1),
    Body("Callisto", "moon", "Jupiter", 504, 7179.28340e9/6.67430e-11, 2_410_300,
         "#81796c", "Callisto", "#c2b9aa", .7, 2.3, .19, 16.689017, 3.1),
)

BODY_INDEX = {body.name: index for index, body in enumerate(BODIES)}
if len(BODY_INDEX) != len(BODIES):
    raise ValueError("Body names must be unique.")
for body in BODIES:
    if body.parent is not None and body.parent not in BODY_INDEX:
        raise ValueError(f"Unknown parent {body.parent!r} for {body.name}.")

EMISSIVE_INDICES = tuple(index for index, body in enumerate(BODIES) if body.emissive)
if len(EMISSIVE_INDICES) != 1:
    raise ValueError("The renderer currently requires exactly one emissive primary light.")
PRIMARY_LIGHT_INDEX = EMISSIVE_INDICES[0]

PHOTOMETRIC_REFERENCE_INDICES = tuple(
    index for index, body in enumerate(BODIES) if body.photometric_reference)
if len(PHOTOMETRIC_REFERENCE_INDICES) != 1:
    raise ValueError("Exactly one reflected-light reference body is required.")
PHOTOMETRIC_REFERENCE_INDEX = PHOTOMETRIC_REFERENCE_INDICES[0]

PARENT_INDICES = tuple(
    None if body.parent is None else BODY_INDEX[body.parent] for body in BODIES)
BODY_TEXTURE_NAMES = frozenset(
    name for body in BODIES
    for name in (
        body.texture,
        body.night_texture,
        body.cloud_texture,
        body.rings.texture if body.rings is not None else None,
    )
    if name is not None
)


def body_index(name):
    """Return a stable runtime index without embedding catalog order in callers."""
    return BODY_INDEX[name]
