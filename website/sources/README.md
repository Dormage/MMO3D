# Artwork masters

Open the .ora files in Krita or GIMP. The six scene sprites, duo and climb illustrations in originals are the source artwork. The OpenRaster hero contains a correctly sized and placed character layer.

To regenerate the export in this repository, put the website art pack in website/assets, then run bash publish.sh from website/sources with Node 22, sharp, pngjs, jszip and Python with reportlab and pypdf available. Set PDF_PYTHON for an alternative interpreter. The atlas reads ../../data/regions.json and ../../data/road_portals.json. Existing film assets and stills are retained. The art ZIP can be used without the source scripts.
