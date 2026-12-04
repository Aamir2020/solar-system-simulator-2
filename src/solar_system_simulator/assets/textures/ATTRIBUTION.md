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
The simulation uses Pluto's center (Horizons 999); Charon's gravity is not modeled.

Solar System Scope texture files remain under CC BY 4.0; the repository's MIT license applies
to application code, not these third-party images. Attribution and the license
link are also accessible in the application's Help dialog.
