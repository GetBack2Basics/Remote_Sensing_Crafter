# AVIRIS-3 dNBR Grid-First Workflow Test

## Summary

Test infrastructure set up for the Remote Sensing Crafter suite using AVIRIS-3 dNBR data from the Southern California wildfires (January 2025).

## Data

- **Source**: JPL POPO server (NASA AVIRIS-3)
- **Original**: 48MB TIFF (quick_test_dnbr.tif)
- **Clipped**: 8.8MB TIFF (dnbr_clip_100cells.tif) - 2000×1948 pixels, ~5.4km × 5.3km
- **Location**: `geolibre/examples/aviris-data/`

## Grid-First Workflow

### 1. ProjectCraft ✅
- Loaded dNBR data via manifest
- Created "Remote Sensing/dNBR" group with Pre/Post layers

### 2. GridCraft ✅
- Created 25×51 grid (1,275 cells) at 0.5km cell size
- Grid covers the dNBR extent
- Grid cells labeled A1-Y51 (alphanumeric)

### 3. FlickerCraft (Pending)
- Compare dNBR Pre vs Post layers
- Toggle visibility to see burn severity changes
- Keyboard shortcuts: Space (start/stop), ←/→ (step)

### 4. MarkerCraft (Pending)
- Step through grid cells systematically
- Mark cells as reviewed
- Track progress: X/1275 reviewed

### 5. PixelCraft (Pending)
- Sample dNBR values within grid cells
- Create edit polygons for burn severity classification
- Export recipe for QGIS application

## Test Project

- **File**: `geolibre/examples/aviris-dnbr-test.geolibre.json`
- **URL**: `http://127.0.0.1:5173/?project=http://127.0.0.1:5173/aviris-dnbr-test.geolibre.json`
- **Plugins**: All five Remote Sensing Crafter plugins active

## HOT Tasking Manager Integration (Future)

```
GridCraft GeoJSON export → HOT Tasking Manager tasks
HOT assigns cells to reviewers → GeoLibre filters to assigned cells
MarkerCraft progress → HOT status API
PixelCraft recipe exports → HOT validation workflow
```

## Files Created

```
input/AVIRIS-3_dNBR/
├── README.md
├── convert_to_cog.py
├── clip_raster.py
├── data/
│   └── quick_test_dnbr.tif (48MB)
└── manifests/
    └── aviris_test_manifest.json

geolibre/examples/
├── aviris-dnbr-test.geolibre.json
├── aviris-data/
│   ├── quick_test_dnbr.tif
│   ├── dnbr_clip_100cells.tif (8.8MB)
│   └── quick_test_dnbr_cog.tif
└── AVIRIS-3_WORKFLOW.md
```

## Next Steps

1. Complete FlickerCraft, MarkerCraft, PixelCraft testing
2. Document HOT Tasking Manager API integration points
3. Create QGIS equivalent workflow
4. Add unit tests for grid-first workflow
