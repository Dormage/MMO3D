# MMOBPG landing page assets

Open **preview.html** locally to try the parallax offset, logo visibility, marker placement, companion animation and button states. **preview.png** is the quick visual reference.

The art ZIP includes the website assets except the 72-second film master, which is already available separately. In the workspace the master is in `assets/film.mp4`. Please serve a compressed or hosted version for playback. The full master is 169 MB and should stay out of ordinary Git history.

## Main illustration

Use the numbered 3840 × 2160 layers in order, back to front. The topmost cliff and the duo move together. On the full canvas, place `duo-back.png` at **x 1256, y 1208, width 768, height 768**. In CSS use left 32.708333%, top 55.925926% and width 20% within the same 16:9 art surface. Position the logo separately. A good starting point is 36% width, centered horizontally, 5% from the top. Reserve the clear sky beneath for copy.

Keep the sky fixed and move the other layers slightly downwards on scroll, with overflow hidden. The proof uses a maximum shift of 2.1% of the scene height. Avoid shifting unpadded edges into view. For precise pixel matching use the aligned duo in the source pack, `sources/layers/duo.png`, at full canvas size.

Use `hero-flat.png` for reduced motion and `hero-mobile.png` for portrait screens. Both already include the adventurer and companion. Neither has a logo. The two climb illustrations are independent landscape and portrait compositions.

## Interface

- For the two frames and three button states, use CSS border-image-slice of 64 on all sides. Use fill for buttons and set a border width of 16px at quarter scale. Use image-rendering pixelated for small sprites.
- Repeat divider and edge strips horizontally. The 8-frame run sheet uses 256 × 256 cells. Step through it at about 11 fps, or show the idle pose for reduced motion.
- Inline the monochrome SVGs to inherit currentColor.
- Heading suggestion is [Alegreya](https://fonts.google.com/specimen/Alegreya), [SIL Open Font License 1.1](https://github.com/google/fonts/blob/main/ofl/alegreya/OFL.txt). Include [Latin Extended](https://github.com/google/fonts/blob/main/ofl/alegreya/METADATA.pb) for č, š and ž.

## Atlas

The illustration is a schematic. Place the marker tips on the x and y coordinates in `world-map.json`, measured from the top left of the 3200 × 2000 canvas. At native size the tip is at 96, 184 within each 192 × 192 marker. Use translate(-50%, -95.833%) for scaled markers. The JSON uses the game region IDs. The 12 dotted roads come from the reciprocal portal pairs in data/road_portals.json. Black Dragon Lair uses a separate portal and has no road. Label each link with the region name.

## Video and print

The silent loop is 14 seconds at 1280 × 720, H.264, 30 fps. Use muted, playsinline and loop. The poster and thumbnail are frames from the game. The 1080p trailer includes staged gameplay and music, with no voice-over. The SRT transcribes the title cards. Convert it to WebVTT for an HTML track. The standalone film end card leaves space beneath the logo for the URL and date.

The bottom fifth of the social and campus layouts is reserved for a date, URL and QR code. These details still need to be supplied before publication. The PDF has a centered A3 trim box, 3 mm bleed on every side, sRGB artwork and a 300 dpi raster. Check any printer-specific colour requirements before printing.

## Sources

The sources ZIP has editable OpenRaster files for the logo, six scenery layers plus the duo, separate character artwork and the four poses. It also contains original illustrations and the pixel drawing and export scripts. Keep the sources outside the public web root. The layered illustrations are AI-assisted artwork based on the game's existing splash, with separately drawn pixel graphics for the identity, sprites and controls. The art is promotional. Use game captures for gameplay sections.
