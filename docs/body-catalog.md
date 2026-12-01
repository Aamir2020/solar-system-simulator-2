# Body catalog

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
