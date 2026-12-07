# Planet and sky image maps

Creator: **Solar System Scope / INOVE**.
Source: https://www.solarsystemscope.com/textures/
License: **Creative Commons Attribution 4.0 International (CC BY 4.0)**.
License terms: https://creativecommons.org/licenses/by/4.0/

The ten planet/Sun/Moon maps, Earth night and cloud maps, and Saturn's RGBA ring
map are unmodified downloads from the creator's 2K pack. The skybox uses the
unmodified 8K Stars + Milky Way panorama from the same collection.
`manifest.json` records each original URL, dimensions, and SHA-256 digest. The
files are renamed neither for distribution nor rendering. GPU resampling,
spherical projection, and simulated lighting occur at runtime only.

These maps are based on NASA imagery and elevation data, with colors adjusted
by the creator using spacecraft and telescope photographs. The creator notes
that unmapped gaps may use invented terrain and colors are enhanced. They are
visual reference maps, not live NASA data, raw spacecraft products, or measured
planet rotation. Venus uses the atmosphere map rather than its radar surface.
The Sun is emissive; gas giants show atmospheric imagery. Surface maps wrap
actual sphere meshes. Cloud coverage and night lights are static source imagery.
The renderer uses illustrative body axes and initial texture phases. Surface
rotation follows published sidereal periods; Earth's cloud drift is illustrative.
Saturn's ring map wraps a tilted annulus, receives Saturn's finite-Sun shadow,
and casts an opacity-based shadow back onto the planet.
The sky is direction sampled and oriented for presentation, not a calibrated
star chart. The 8K source is resampled to at most 4K on GPU upload to limit memory.

The Ceres map is a separate, unmodified 1024×512 Dawn Framing Camera global
mosaic preview hosted by USGS Astrogeology:
https://astrogeology.usgs.gov/search/map/ceres_dawn_fc_global_mosaic_140m
Credit: NASA/JPL-Caltech/UCLA/MPS/DLR/IDA. It is grayscale spacecraft imagery,
not a true-color albedo map; baked-in illumination and dark polar gaps remain.
Its URL and checksum are recorded in the manifest. It is not part of the
Solar System Scope CC BY pack.

Pluto uses the unmodified New Horizons global color map from NASA:
https://science.nasa.gov/resource/pluto-global-color-map/
Credit: NASA/JHUAPL/SwRI. This is a processed Ralph/MVIC three-filter composite
from the July 2015 flyby, not a uniformly resolved true-color surface survey.
The original map's unmapped southern regions remain dark; no terrain is invented
to fill them. Its download URL, dimensions, and checksum are in the manifest.
It is separate from the Solar System Scope pack. Pluto's physical constants use
https://nssdc.gsfc.nasa.gov/planetary/factsheet/plutofact.html .
The simulation uses separate centers for Pluto (Horizons 999) and Charon (901).

Charon uses the unmodified 1024×512 New Horizons LORRI/MVIC global mosaic
preview hosted by USGS:
https://astrogeology.usgs.gov/search/map/charon_new_horizons_lorri_mvic_global_mosaic_300m
Credit: NASA/Johns Hopkins University Applied Physics Laboratory/Southwest
Research Institute. This grayscale mosaic has variable resolution and baked-in
lighting; it is not a true-color map. Unmapped southern terrain remains black.
It is separate from the Solar System Scope pack. Charon's mass, radius, albedo,
and rotation period use the NASA Pluto fact sheet linked above. Its illustrative
axis matches Pluto's; physical tidal locking and exact surface orientation are
not modeled. Point colors and display sizes are presentation choices.

The four Galilean moons use unmodified 1024×512 USGS spacecraft mosaic previews,
credited to NASA/JPL/USGS:

- Io: https://astrogeology.usgs.gov/search/map/io_galileo_ssi_global_color_merge_mosaic_1km
- Europa: https://astrogeology.usgs.gov/search/map/europa_voyager_galileo_ssi_global_mosaic_500m
- Ganymede: https://astrogeology.usgs.gov/search/map/ganymede_voyager_galileo_ssi_global_mosaic_1km
- Callisto: https://astrogeology.usgs.gov/search/map/callisto_galileo_voyager_global_mosaic_1km

These are simple cylindrical surface maps, not geological overlays. Io uses a
processed Galileo color composite; the others use grayscale Voyager/Galileo
imagery. Coverage gaps, variable resolution, and source illumination remain.
Io's generic source filename `full.jpg` is stored as `io_galileo_color_merge.jpg`;
its bytes are unchanged. Original URLs, dimensions, and checksums are recorded
in the manifest. These maps are separate from the Solar System Scope pack.

Galilean moon radii and GM values use https://ssd.jpl.nasa.gov/sats/phys_par/ .
Masses are GM divided by the simulation's gravitational constant. Albedos and
synchronous rotation periods use
https://nssdc.gsfc.nasa.gov/planetary/factsheet/joviansatfact.html .
Axes are illustratively aligned with Jupiter, and point colors are presentation
choices, not calibrated photometry. Neither exact orientation nor tidal locking
is enforced.

Solar System Scope texture files remain under CC BY 4.0; the repository's MIT license applies
to application code, not these third-party images. Attribution and the license
link are also accessible in the application's Help dialog.
