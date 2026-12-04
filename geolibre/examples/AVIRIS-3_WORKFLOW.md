# AVIRIS-3 dNBR Grid-First Workflow Test

## Test Data

- **dNBR Quick Test (48MB)**: AVIRIS-3 dNBR tile for Southern California wildfires
- **Location**: `input/AVIRIS-3_dNBR/data/quick_test_dnbr.tif`
- **Source**: JPL POPO server
- **Format**: TIFF (GeoLibre loads via ProjectCraft)

## Grid-First Workflow

1. **ProjectCraft** → Load dNBR data
   - Open ProjectCraft panel
   - Load manifest: `input/AVIRIS-3_dNBR/manifests/aviris_test_manifest.json`
   - Click "Add layers"

2. **GridCraft** → Create review grid
   - Use dNBR extent as source
   - Set scale: 1:25,000 (SLATS scale)
   - Create grid with alphanumeric labels
   - Grid cells = work units

3. **FlickerCraft** → Compare layers
   - Add multiple dNBR tiles
   - Set interval: 1-2 seconds
   - Compare within grid cells

4. **MarkerCraft** → Progress tracking
   - Select grid layer
   - Step through cells (N+Click)
   - Mark cells as reviewed

5. **PixelCraft** → Inspect & edit
   - Sample dNBR values
   - Create edit polygons
   - Export recipe

## HOT Tasking Manager Integration (Future)

```
GridCraft GeoJSON export → HOT Tasking Manager tasks
HOT assigns cells → GeoLibre filters to assigned cells
MarkerCraft progress → HOT status API
```

## Testing

```bash
cd geolibre
npm run install:desktop
npm run launch examples/aviris-dnbr-test.geolibre.json
```

Then:
1. Open ProjectCraft → Load sample manifest
2. Open GridCraft → Create grid over dNBR
3. Open MarkerCraft → Step through grid cells
4. Open PixelCraft → Sample dNBR values
