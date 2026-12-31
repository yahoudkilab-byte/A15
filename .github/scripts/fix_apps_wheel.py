from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")

old = """    var size = iconPx
    var lastRings = listOf<Int>()
    var lastRadii = listOf<Float>()
    repeat(14) {
        val rings = ArrayList<Int>()
        val radii = ArrayList<Float>()
        var remaining = count
        var radius = maxRadius
        while (remaining > 0 && radius > centerRadius + size * 0.55f) {"""

new = """    // Scale the wheel to the available viewport. On compact/landscape screens
    // the original fixed center radius could leave no ring at all, producing
    // empty geometry arrays that crashed AppsScreen while indexing an item.
    val safeRadius = max(0f, maxRadius)
    val effectiveCenter = min(centerRadius, safeRadius * 0.30f)
    var size = min(iconPx, max(24f, safeRadius * 0.35f))
    var lastRings = listOf<Int>()
    var lastRadii = listOf<Float>()
    repeat(14) {
        val rings = ArrayList<Int>()
        val radii = ArrayList<Float>()
        var remaining = count
        var radius = safeRadius
        while (remaining > 0 && radius > effectiveCenter + size * 0.55f) {"""

if old not in source:
    raise SystemExit("Expected wheel geometry block not found; refusing unsafe edit")
source = source.replace(old, new, 1)

old_end = """    return buildGeometry(size, lastRings, lastRadii)
}"""
new_end = """    // Always return arrays sized for every item. If the viewport is extremely
    // small, place the items on a compact fallback ring rather than crashing.
    if (lastRings.isEmpty() && count > 0) {
        lastRings = listOf(count)
        lastRadii = listOf(safeRadius)
    }
    return buildGeometry(size, lastRings, lastRadii)
}"""

if old_end not in source:
    raise SystemExit("Expected geometry return block not found; refusing unsafe edit")
source = source.replace(old_end, new_end, 1)
path.write_text(source, encoding="utf-8")
print("Patched compact-screen wheel geometry safely")
