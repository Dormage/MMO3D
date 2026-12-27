// Final built-in image generation requests. Paths refer to the masters archive.
const prompts = {
  "arming_sword": {
    "filename": "arming_sword.png",
    "references": [
      "originals/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nArming sword. One straight, broad, simple silver steel blade running from bottom left hilt to upper right sharp point at 45 degrees. Blade about 70 percent of total length. Substantial steel bevels, bright cutting edge, a subtle central fuller, lightly nicked, compact straight plain steel crossguard with flat squared ends. Saddle brown leather grip wound in bands. Flat round iron disc pommel. Make it sturdy and clearly readable, NO jewels gold or fancy decoration."
  },
  "plate_helmet": {
    "filename": "plate_helmet.png",
    "references": [
      "originals/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nPlate helmet. One empty medieval great helm, facing directly forward, symmetric, three dimensional, exactly matching the slight overhead view, softly peaked pale steel crown, strong central raised silver nasal strip, sharply cut narrow dark eye slits, two neat grids of round breathing holes in the lower cheek plates. Dark bluish violet steel shadows, warm white crown highlight, subtle riveting, fine wear and hammered silver edges. No face, no neck, no plume, no horns or gold."
  },
  "cloth_robe": {
    "filename": "cloth_robe.png",
    "references": [
      "originals/cloth_robe.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nCloth robe. One front view, empty dove-grey fantasy cloth robe with short angular flared ivory sleeves stretching diagonally outward on each side, thick folded pale V neck, dark charcoal narrow fabric waistband, a slightly flaring short split draped skirt with a central crease. Beautiful chunky fabric folds and piping along the hem, slightly cool gray shadow planes, enough contrast to distinguish waist. Empty neck is a V-shaped cutout. Only the garment. No armor, no hood, no mannequin, no head, no hands, no pants. Do not elongate."
  },
  "brookglass_ring": {
    "filename": "brookglass_ring.png",
    "references": [
      "originals/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nBrookglass Ring. One chunky silver signet ring, as in reference tilted three-quarter presentation with the band hole toward bottom and face near top. Open visible elliptical TRANSPARENT finger hole, sculptural curling polished silver shoulders with small blue teardrop inlays. Center is a large round azure glass gem holding a luminous curling cyan ocean wave motif, strong white wave crest curling to the right visible at small size. No gold or separate effects. Keep graceful bold flowing lines and crisp reflections."
  },
  "wood_log": {
    "filename": "logs.png",
    "references": [
      "originals/logs.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nWood Log. A compact triangular stack of exactly THREE aligned short cylindrical logs with rich chestnut bark, two at base and one balanced above. Close isometric view like original, all THREE pale honey-colored round sawn end faces at lower left pointing toward us, logs recede to upper right, visible concentric growth rings. Deep grooves in warm chunky bark, one tiny green sprout attached on right of the top log. No ropes, no axe, no ground, no loose chips."
  },
  "knowledge_essence": {
    "filename": "essence.png",
    "references": [
      "originals/essence.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nKnowledge Essence. A single compact swirling magical wisp. Very prominent, READABLE white-hot double spiral sweeping into the center on a rich cyan-blue body. Wrap in sculptural translucent curling lavender and violet flame wisps like the reference, taper into a thin loose S-shaped lick above and below, a handful of bright diamond-like floating cyan and lavender sparks. High contrast, jewel-tone, intense light and rich luminous volumes inside the silhouette with sharp distinct edges to the curling tendrils, dark gaps between curls. No physical orb or bottle, no fog outside, no backdrop."
  },
  "cloth_hood": {
    "filename": "cloth_hood.png",
    "references": [
      "originals/cloth_hood.png",
      "masters/cloth_robe.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Cloth Hood. Ivory hood with uneven angular folds, a deep empty face opening and shoulder flaps. Show soft stitched cloth around the opening."
  },
  "leather_helmet": {
    "filename": "leather_helmet.png",
    "references": [
      "previous/leather_helmet.png",
      "masters/leather_tunic.png",
      "masters/cloth_hood.png"
    ],
    "prompt": "Create one premium 3D fantasy RPG item icon on a genuinely transparent square canvas. Edit target is the leather helmet, replace it completely with a supple chestnut LEATHER HOOD. Reference 2 is the matching leather tunic for leather color, polished grain and lighting. Reference 3 is an example of a cloth hood for isolated shape and scale. Design a ranger's brown leather hood: broad pointed brow gently peaked in the center, thick golden-tan stitched leather hem encircling the shadowy empty face opening, deep chocolate lining, slightly swept-back soft folded crown, short flared layered leather cowl with a small diamond brass clasp where it meets below the face. Distinct from a helmet, no feather. Near frontal, slight three-quarter view. Crisp stylized painterly game render, warm amber upper left light and thin cool blue rim right. Simple readable silhouette at 48px. Empty, no face or person, no text, no frame, no particles, no ground or drop shadow. Leave 6% transparent padding all around."
  },
  "mail_coif": {
    "filename": "mail_coif.png",
    "references": [
      "originals/mail_coif.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Mail Coif. Rounded chain hood with dark face aperture, bright alternating metal links and narrow chin band."
  },
  "leather_tunic": {
    "filename": "leather_tunic.png",
    "references": [
      "originals/leather_tunic.png",
      "masters/cloth_robe.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Leather Tunic. Warm chestnut sleeveless jerkin with wide angular shoulders, a dark belt and a square silver buckle."
  },
  "mail_hauberk": {
    "filename": "mail_hauberk.png",
    "references": [
      "originals/mail_hauberk.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Mail Hauberk. Short-sleeved silver mail shirt with dark collar and hem. Cluster interlocking links into readable bands of light."
  },
  "plate_chestplate": {
    "filename": "plate_chestplate.png",
    "references": [
      "originals/plate_chestplate.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Plate Chestplate. Rounded lavender-gray steel breastplate, pale curved neckline, raised shoulders and broad central planes."
  },
  "cloth_pants": {
    "filename": "cloth_pants.png",
    "references": [
      "originals/cloth_pants.png",
      "masters/cloth_robe.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Cloth Pants. Cream fabric pair with a taupe waistband and dark central gap. Use gathered folds and softly sewn hems to read as cloth. Make the pair recognizably wearable fantasy leggings, with full-length legs."
  },
  "leather_pants": {
    "filename": "leather_pants.png",
    "references": [
      "originals/leather_pants.png",
      "masters/cloth_robe.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Leather Pants. Shared source with cloth pants. Keep the same stance and waistband, translate the leg panels to warm tan hide with reinforced seams and brown cuffs. Make the pair recognizably wearable fantasy leggings, with full-length legs. The written description takes priority over the shared sprite in image 1 for material and color."
  },
  "mail_leggings": {
    "filename": "mail_leggings.png",
    "references": [
      "originals/mail_leggings.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Mail Leggings. Pale paired legs with narrow waist and an open inner gap. Add small linked steel rows and darker edging to distinguish mail from cloth. Make the pair recognizably wearable fantasy leggings, with full-length legs."
  },
  "plate_leggings": {
    "filename": "plate_leggings.png",
    "references": [
      "originals/plate_leggings.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Plate Leggings. Paired steel thigh and knee plates joined by a dark belt. Preserve the silver caps and gaps between articulated sections. Make the pair recognizably wearable fantasy leggings, with full-length legs."
  },
  "cloth_shoes": {
    "filename": "cloth_shoes.png",
    "references": [
      "originals/cloth_shoes.png",
      "masters/cloth_robe.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Cloth Shoes. Two low chestnut cloth slippers in front view, softly creased uppers and dark flat soles. Keep the pair separated."
  },
  "leather_boots": {
    "filename": "leather_boots.png",
    "references": [
      "originals/leather_boots.png",
      "masters/cloth_robe.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Leather Boots. Pair of tall brown boots with wide flared cuffs and slightly outward toes. Highlight stitched edges and warm worn hide."
  },
  "mail_boots": {
    "filename": "mail_boots.png",
    "references": [
      "originals/mail_boots.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Mail Boots. Two short dark gunmetal boots with separate ankle cuffs, steel links and a muted violet reflection on the toes."
  },
  "plate_boots": {
    "filename": "plate_boots.png",
    "references": [
      "originals/plate_boots.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Plate Boots. Two compact steel sabatons, bright overlapping toe plates and dark gray edges. Keep the small gap between the pair."
  },
  "cape": {
    "filename": "cape.png",
    "references": [
      "originals/cape.svg.png",
      "masters/cloth_robe.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Cape. Wine-red cape with angular gold-trimmed folds, high dark collar and turquoise diamond clasp. Preserve the asymmetrical sweep to the right."
  },
  "pickaxe": {
    "filename": "pickaxe.png",
    "references": [
      "originals/pickaxe.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Pickaxe. Head at upper left, wooden handle descending right. Slim double-ended blue-gray pick on a dark brown shaft."
  },
  "woodcutting_axe": {
    "filename": "woodcutting_axe.png",
    "references": [
      "originals/woodcutting_axe.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Woodcutting Axe. Head at upper left, wooden haft descending right. One broad steel chopping edge and squared poll, visibly heavier than the pick."
  },
  "venom_extractor": {
    "filename": "venom_extractor.png",
    "references": [
      "originals/venom_extractor.svg.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Venom Extractor. Brass-banded glass vial leaning right with luminous green liquid, a downward-left needle and a cyan lightning spark on top."
  },
  "katana": {
    "filename": "katana.png",
    "references": [
      "originals/katana.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Katana. Slender silver single edge rising right with slight upsweep, small disk guard and long dark grip wrapped in rusty red diamonds."
  },
  "longsword": {
    "filename": "longsword.png",
    "references": [
      "originals/longsword.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Longsword. Broad straight blade pointing upper right, double fuller, bright orange-gold crossguard with round tips, brown leather grip."
  },
  "scimitar": {
    "filename": "scimitar.png",
    "references": [
      "originals/scimitar.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Scimitar. Reverse diagonal, hilt at upper right. Short gold guard and a broad silver belly curving into the lower-left point."
  },
  "flail": {
    "filename": "flail.png",
    "references": [
      "originals/flail.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Flail. Brown diagonal handle at left, iron chain arching over to a single heavy spiked ball hanging at the lower right. Leave air inside the arch."
  },
  "mace": {
    "filename": "mace.png",
    "references": [
      "originals/mace.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Mace. Straight leather-bound haft rising right, small gold collars and one rigid steel star head with long pyramidal spikes."
  },
  "waraxe": {
    "filename": "waraxe.png",
    "references": [
      "originals/waraxe.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Waraxe. Long brown pole rising right with a pair of opposed silver crescent blades. Preserve the slim bronze mounting bands."
  },
  "trident": {
    "filename": "trident.png",
    "references": [
      "originals/trident.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Trident. Three silver barbed tines, tallest at center, on a diagonal brown shaft with a gold fork collar. Keep daylight between tines."
  },
  "scythe": {
    "filename": "scythe.png",
    "references": [
      "originals/scythe.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Scythe. Slender shaft rising right to a steel hook that sweeps down the right side. Keep the gold fastenings and wrapped foot."
  },
  "long_spear": {
    "filename": "long_spear.png",
    "references": [
      "originals/long_spear.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Long Spear. Long warm wood shaft from lower left to a small silver leaf point at upper right, with a pair of short side lugs."
  },
  "curse_staff": {
    "filename": "diamon_staff.png",
    "references": [
      "originals/diamon_staff.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Curse Staff. Tall upright copper shaft, wrapped neck and angular open fork around a dark diamond focus. Preserve the antler-like tips."
  },
  "loop_staff": {
    "filename": "loop_staff.png",
    "references": [
      "originals/loop_staff.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Fire Staff. Upright gold staff with a large empty polygonal loop and a small pointed foot. Keep the opening clear."
  },
  "s_staff": {
    "filename": "s_staff.png",
    "references": [
      "originals/s_staff.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Druid Staff. Upright amber branch with a double S curl, twig offshoot and tiny bands at its base. Keep its curved profile distinct from the loop staff."
  },
  "great_bow": {
    "filename": "great_bow.png",
    "references": [
      "originals/great_bow.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Great Bow. Bow leans right with string on the left. Long smooth golden wood limbs and a simple bound center grip."
  },
  "recurve_bow": {
    "filename": "recurve_bow.png",
    "references": [
      "originals/recurve_bow.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Recurve Bow. Narrow ornate amber bow with hooked tips, dark hand wrap and string on the right. Maintain its asymmetry."
  },
  "aspis": {
    "filename": "aspis.png",
    "references": [
      "originals/aspis.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Aspis. Circular shield of vertical honey oak planks with a riveted gold rim and raised gold lambda at center."
  },
  "round_shield": {
    "filename": "round_shield.png",
    "references": [
      "originals/round_shield.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Round Shield. Round chestnut wood shield with an iron rim and a single domed steel boss. Leave broad planks visible around the boss."
  },
  "kite_shield": {
    "filename": "kite_shield.png",
    "references": [
      "originals/kite_shield.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Kite Shield. Cool dark steel teardrop, high peaked crown, riveted edge, central vertical rib and round boss above the taper."
  },
  "tower_shield": {
    "filename": "tower_shield.png",
    "references": [
      "originals/tower_shield.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Tower Shield. Tall, pale rectangular shield with rounded ends, dark horizontal steel bands and a small central boss. Keep it distinctly taller than the kite."
  },
  "ashen_oath_ring": {
    "filename": "ashen_oath_ring.png",
    "references": [
      "originals/ashen_oath_ring.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Ashen Oath Ring. Thick charcoal signet, ash-gray oval seal with a black branching rune and tiny ember-orange cracks at the edges. Keep a clearly visible transparent elliptical finger hole and the same three-quarter pose as the second image."
  },
  "embercoil_ring": {
    "filename": "embercoin_ring.png",
    "references": [
      "originals/embercoin_ring.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Embercoil Ring. Dark bronze band wrapping around a red-orange incandescent bead in a flowing flame spiral. Keep the pointed flame at upper right. Keep a clearly visible transparent elliptical finger hole and the same three-quarter pose as the second image."
  },
  "mossbound_ring": {
    "filename": "mossbound_ring.png",
    "references": [
      "originals/mossbound_ring.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Mossbound Ring. Bronze vine shank with moss, oval leaf-green face and black branching rune. Show the green inset at thumbnail size. Keep a clearly visible transparent elliptical finger hole and the same three-quarter pose as the second image."
  },
  "starling_ring": {
    "filename": "starling_ring.png",
    "references": [
      "originals/starling_ring.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Starling Ring. Silver feather-like shoulders flanking a deep navy oval. Preserve the single large white four-point star. Keep a clearly visible transparent elliptical finger hole and the same three-quarter pose as the second image."
  },
  "ironroot_ring": {
    "filename": "ironroot_ring.png",
    "references": [
      "originals/ironroot_ring.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Ironroot Ring. Black iron signet with bronze root carving on a dark round face. Keep the brown roots crossing the broad shoulders. Keep a clearly visible transparent elliptical finger hole and the same three-quarter pose as the second image."
  },
  "gilded_moth_ring": {
    "filename": "gilded_moth_ring.png",
    "references": [
      "originals/gilded_moth_ring.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Gilded Moth Ring. Warm yellow-gold band with a pale moth in relief, two spread pairs of wings and an oval honey-colored body. Keep a clearly visible transparent elliptical finger hole and the same three-quarter pose as the second image."
  },
  "hollow_moon_ring": {
    "filename": "hollow_moon_ring.png",
    "references": [
      "originals/hollow_moon_ring.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Hollow Moon Ring. Cool indigo-silver ring with a luminous crescent around a bright lunar disk and scattered tiny white stars. Keep a clearly visible transparent elliptical finger hole and the same three-quarter pose as the second image."
  },
  "thornsignet_ring": {
    "filename": "thornsignet_ring.png",
    "references": [
      "originals/thornsignet_ring.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Thornsignet Ring. Blackened metal ring, knotted thorn tracery over a dark oval and restrained crimson slivers on the shank. Keep a clearly visible transparent elliptical finger hole and the same three-quarter pose as the second image."
  },
  "deepdelver_ring": {
    "filename": "deepdveler_ring.png",
    "references": [
      "originals/deepdveler_ring.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Deepdelver Ring. Heavy dark carved band with a large faceted sapphire and matching small blue shard clusters projecting at both sides. Keep a clearly visible transparent elliptical finger hole and the same three-quarter pose as the second image."
  },
  "sunward_amulet": {
    "filename": "sunward_amulet.png",
    "references": [
      "originals/sunward_amulet.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Sunward Amulet. Gold pendant shaped like a many-rayed sun, glowing honey center, concentric circular rim and small square bail. Pendant only, no chain."
  },
  "veilstitch_amulet": {
    "filename": "veilstitch_amulet.png",
    "references": [
      "originals/veilstitch_amulet.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Veilstitch Amulet. Pale oval lilac gemstone in silver threadwork. Preserve the loop, stitched lattice and two loose lavender ends at lower right. Pendant only, no chain."
  },
  "stormglass_amulet": {
    "filename": "stormglass_amulet.png",
    "references": [
      "originals/stormglass_amulet.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Stormglass Amulet. Electric-blue diamond with a lightning vein framed by symmetrical curling silver prongs. Keep the top ring and pointed base. Pendant only, no chain."
  },
  "verdant_amulet": {
    "filename": "verdant_amulet.png",
    "references": [
      "originals/verdant_amulet.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Verdant Amulet. Upright green oval leaf gem inside a gold teardrop frame with sprouting green vines, gold loop and tiny green drop. Pendant only, no chain."
  },
  "nullstone_amulet": {
    "filename": "nullstone_amulet.png",
    "references": [
      "originals/nullstone_amulet.png",
      "masters/brookglass_ring.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Nullstone Amulet. Dark diamond-shaped pendant with a curled black bail, four small violet accents and a near-black circular core. Edge-light the outer metal. Pendant only, no chain."
  },
  "scavenged_wood": {
    "filename": "wood_t1.png",
    "references": [
      "originals/wood_t1.png",
      "masters/logs.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Scavenged Wood. Loose crossed pile of broken planks with warm exposed grain, a knot hole, splintered ends and a few small chips."
  },
  "seasoned_wood": {
    "filename": "wood_t2.png",
    "references": [
      "originals/wood_t2.png",
      "masters/logs.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Seasoned Wood. Compact flush stack of golden olive boards, squared ends at lower left and long parallel dark grain lines."
  },
  "treated_wood": {
    "filename": "wood_t3.png",
    "references": [
      "originals/wood_t3.png",
      "masters/logs.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Treated Wood. Pale honey-colored planks with polished edges and offset, staggered layers. Keep this the lightest lumber."
  },
  "densified_wood": {
    "filename": "wood_t4.png",
    "references": [
      "masters/wood_t2.png"
    ],
    "prompt": "Redraw the following item as a polished modern high-resolution 3D fantasy RPG inventory icon. Use the attached artwork ONLY as a rendering style and lighting reference, draw a different subject as described. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nDensified Wood. ONE dense stack of hewn square timber beams made from deep espresso dark walnut, smoky umber with cool almost black lowlights and a few thin golden brown grain lines. Crisp shape and LARGE flat square cut ends on the near side left. Stack of exactly FOUR thick long square-section beams arranged in a symmetrical two by two bundle. All four square ends facing lower left, all extend back toward upper right. No stagger, no straps, darker, thicker, squarer than the planks in the reference. Concentric growth rings at cut faces. No magical elements or orange glow."
  },
  "tempered_wood": {
    "filename": "wood_t5.png",
    "references": [
      "originals/wood_t5.png",
      "masters/logs.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Tempered Wood. Stack of reddish, heat-darkened planks, irregular staggered ends with amber grain streaks along their length."
  },
  "primordial_wood": {
    "filename": "wood_t6.png",
    "references": [
      "originals/wood_t6.png",
      "masters/logs.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Primordial Wood. Dark rich planks enlivened by luminous green spiral grain, small leaves and glowing growth rings on the ends."
  },
  "ore": {
    "filename": "ore.png",
    "references": [
      "originals/ore.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Iron Ore. Three irregular charcoal rocks in a triangular pile, bright iron veins and thin amber fissures. Keep the edges rough."
  },
  "slag_metal": {
    "filename": "metal_t1.png",
    "references": [
      "originals/metal_t1.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Slag Metal. Loose heap of dark broken metal lumps, rectangular chunks, dull brown oxidation and scattered crumbs."
  },
  "smelted_metal": {
    "filename": "metal_t2.png",
    "references": [
      "originals/metal_t2.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Smelted Metal. Three rough cast gray ingots stacked two underneath one, imperfect edges, pitted faces and a warm gray underside."
  },
  "purified_metal": {
    "filename": "metal_t3.png",
    "references": [
      "originals/metal_t3.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Purified Metal. Three clean, bright silver-white ingots with pale icy highlights and crisp beveled ends. Preserve the pyramid."
  },
  "annealed_metal": {
    "filename": "metal_t4.png",
    "references": [
      "originals/metal_t4.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Annealed Metal. Three rose-copper ingots with bright peach bevels and long smooth upper faces."
  },
  "tempered_metal": {
    "filename": "metal_t5.png",
    "references": [
      "originals/metal_t5.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Tempered Metal. Tight bundle of blue-black steel ingots bound by two crossing brown straps. Top bar edges catch cool light."
  },
  "primordial_metal": {
    "filename": "metal_t6.png",
    "references": [
      "originals/metal_t6.png",
      "masters/plate_helmet.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Primordial Metal. Magma-black pile of metal with blazing orange cracks and one upright rune-stamped bar leaning against the right side."
  },
  "knowledge_dust": {
    "filename": "knowledge_t1.png",
    "references": [
      "originals/knowledge_t1.png",
      "masters/essence.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Knowledge Dust. Small triangular mound of glittering violet and cyan grains, with loose sparkling motes around the base."
  },
  "knowledge_fragment": {
    "filename": "knowledge_t2.png",
    "references": [
      "originals/knowledge_t2.png",
      "masters/essence.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Knowledge Fragment. Several separated angular amethyst and blue crystal chips, lit edges and open gaps. Keep the broken cluster distinct from dust."
  },
  "knowledge_shard": {
    "filename": "knowledge_t3.png",
    "references": [
      "originals/knowledge_t3.png",
      "masters/essence.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Knowledge Shard. Floating blue-violet splinters surrounding a larger spiral-marked fragment, with tiny diamond sparks."
  },
  "knowledge_core": {
    "filename": "knowledge_t4.png",
    "references": [
      "originals/knowledge_t4.png",
      "masters/essence.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Knowledge Core. One elongated blue and violet faceted prism rising right with two small side crystals and a bright central seam."
  },
  "ancient_knowledge": {
    "filename": "knowledge_t5.png",
    "references": [
      "originals/knowledge_t5.png",
      "masters/essence.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Ancient Knowledge. Circular crystalline rosette with pointed violet petals, intensely blue-white center and a thin horizontal ray."
  },
  "primordial_knowledge": {
    "filename": "knowledge_t6.png",
    "references": [
      "originals/knowledge_t6.png",
      "masters/essence.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Primordial Knowledge. Intricate violet cosmic orb held in dark interlocking metal orbits with a tiny hanging jewel and stellar pinpoints."
  },
  "straight_guard": {
    "filename": "straight_guard.png",
    "references": [
      "originals/straight_guard.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Straight Guard. Horizontal silver sword crossguard with small end caps and a dark central vertical tang socket. No blade attached."
  },
  "razor_fang": {
    "filename": "razor_fang.png",
    "references": [
      "originals/razor_fang.png",
      "masters/logs.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Razor Fang. Single curved ivory fang with a wide chipped root at upper right tapering to a sharp leftward tip, warm bone shading."
  },
  "longblade_spine": {
    "filename": "longblade_spine.png",
    "references": [
      "originals/longblade_spine.png",
      "masters/arming_sword.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Longblade Spine. Long steel blade blank pointing upper right, with a strong center ridge, forked ends and serrated projections. No grip."
  },
  "prism_shard": {
    "filename": "delver_crystal.png",
    "references": [
      "originals/delver_crystal.png",
      "masters/essence.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Prismarch Crystal. Upright cobalt crystal cluster rooted in dark stones. Preserve the large central point, flanking blue spires and bright cyan facets."
  },
  "azure_scale": {
    "filename": "azure_scale.png",
    "references": [
      "masters/delver_crystal.png"
    ],
    "prompt": "Redraw the following item as a polished modern high-resolution 3D fantasy RPG inventory icon. Use the attached artwork ONLY as a rendering style and lighting reference, draw a different subject as described. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nAzure Dragon Scale. A SINGLE wide flat armored dragonscale, like an asymmetrical broad convex kite shield with NO metal rim, no setting and NO handle. Face visible. Wide scalloped lobed rounded upper-right end, tapering to a low sweeping point toward lower left. Broad width nearly 80 percent of length. Rich cobalt sapphire blue with striking turquoise growth ridges nested like chevrons, spined central keel of brighter azure, silver pale enamel jagged edge. Naturally reptilian, thick, scuffed, organic. No crystal cluster or fang. No dragon itself."
  },
  "solar_thread": {
    "filename": "whisper_thread.png",
    "references": [
      "originals/whisper_thread.png",
      "masters/logs.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Seraph's Sunthread. Upright wooden spool wound with fine pearly lilac thread and one loose curling end falling to the right."
  },
  "primordial_shard": {
    "filename": "primordial_shard.png",
    "references": [
      "originals/primordial_shard.png",
      "masters/essence.png"
    ],
    "prompt": "Redraw the pictured pixel sprite as a polished modern high-resolution 3D fantasy RPG inventory icon. The reference supplies the exact item identity, orientation and palette. Render a fresh smooth, finely detailed, hand-painted stylized 3D game asset with bold beveled shapes, confident craftsmanship, brilliant controlled highlights, cool occlusion in creases, warm upper-left key light with subtle blue rim along the right edge. Clean anti-aliased silhouette, bold shapes that remain distinct in a 48px slot. ONE square icon 1024x1024 on true transparent alpha. Frame the whole item centered, its longest bounding-box dimension filling about 88% of canvas, with breathing room on all sides. No cast shadow outside the silhouette. No framing, text, watermark, UI, background, checkerboard, pixelation, jagged steps, stickers, or decorative border.\nImage 1 is the exact subject reference. Image 2 is ONLY the approved rendering style reference. Render ONLY the first object. Primordial Shard. Tall central ruby crystal and two smaller red points growing from dark stones. Match the blue cluster composition in deep crimson."
  }
};
