# Body catalog

The catalog currently includes the Sun, eight planets, Earth's Moon, Ceres, Pluto,
Charon, Io, Europa, Ganymede, and Callisto (17 bodies). Lunar
mass, radius, albedo, and rotation period follow the
[NASA Moon fact sheet](https://nssdc.gsfc.nasa.gov/planetary/factsheet/moonfact.html).
The Moon uses Horizons target 301 and the same barycentric frame as the planets.
Its surface orientation is illustrative, not a calibrated lunar attitude model.
Its history is translated with Earth's current position before clipping to one
revolution, so the displayed lunar trail follows Earth. Moons use a separate
half-hour trail history; planets retain daily history. Eclipse shadows model geometric blockage;
Earth's atmospheric refraction and the red appearance of lunar eclipses are absent.

Ceres uses Horizons target **2000001**, not the ambiguous bare ID 1. Its
939.4 km diameter, 62.6284 km³/s² GM, 9.074170-hour rotation period, and
0.090 geometric albedo come from JPL's Small-Body Database. Mass is GM divided
by the simulation's gravitational constant. Its axis and warm-gray distant
point color are illustrative. The Dawn grayscale mosaic is available through
[USGS](https://astrogeology.usgs.gov/search/map/ceres_dawn_fc_global_mosaic_140m);
source lighting and polar gaps remain visible.

`data/catalog.py` is the single source of truth for a simulated object. Each
record contains its NASA Horizons ID, mass, physical radius, parent, texture,
display color and size, albedo, rotation, axial tilt, and optional atmosphere,
surface layers, or ring system.

The physics engine receives masses from this catalog. NASA loading uses its
Horizons IDs. The explorer, camera, trails, photometry, icons, textured spheres,
atmospheres, rings, and eclipse shadows all consume the same records; none of
those systems identifies the Sun, Earth, or Saturn by a fixed numeric position.

Adding an object therefore requires a catalog entry and an attributed texture
entry. Its parent name determines the centre used for its orbit trail. Exactly
one catalog object is currently marked as the primary emissive light, and one
reflective object is the photometric reference. The renderer supports up to 64
of the largest apparent shadow-casting bodies in a view.

Tests use a frozen NASA response fixture. When the simulated body set changes,
that fixture must be regenerated with a response for every catalog entry so the
offline scientific checks continue to describe the same initial state.
