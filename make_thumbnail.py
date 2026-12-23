"""One-off thumbnail IFC: standard basepoint ring marker filled with 20 colored
pie wedges (18° each), each labeled with a discipline code in voxel text, one
wedge exploded out by (4,4). Purely for a screenshot/thumbnail.

    python make_thumbnail.py
"""
import colorsys
import math
import os

from core.config import MarkerConfig, SpatialConfig
from core.marker_builder import (
    new_file, add_spatial, build_cylinder_mesh, build_north_arrow_mesh,
    build_voxel_text_flat, build_voxel_text_on_cylinder, wall_char_height,
    make_surface_style, stable_guid, _pt, _face, _surface_model,
)

R_IN = 10.0          # inner radius (pie radius)
WALL = 1.0           # ring wall
R_OUT = R_IN + WALL  # outer ring radius
H = 3.0              # height
EXPLODE = (15.0, 15.0)  # offset for the one exploded wedge (x, y)

# Standard Norwegian disciplines; padded to 20 with X2 per the request.
LABELS = ["ARK", "IARK", "LARK", "RIB", "RIBp", "RIBfy", "RIV", "RIE", "RIBr",
          "RIA", "RIG", "RIM", "RIVA", "RIVei", "RIEn", "BIMK",
          "ARK2", "RIB2", "RIV2", "RIE2"]
N = len(LABELS)                       # 20
WEDGE = 2 * math.pi / N               # 18°


def build_sector(f, cx, cy, z0, z1, r, a0, a1, steps=16):
    """Solid pie wedge (centre→r, a0→a1) extruded z0..z1."""
    angs = [a0 + (a1 - a0) * i / steps for i in range(steps + 1)]
    ct, cb = _pt(f, cx, cy, z1), _pt(f, cx, cy, z0)
    at = [_pt(f, cx + r * math.cos(a), cy + r * math.sin(a), z1) for a in angs]
    ab = [_pt(f, cx + r * math.cos(a), cy + r * math.sin(a), z0) for a in angs]
    faces = []
    for i in range(steps):
        faces.append(_face(f, [ct, at[i], at[i + 1]]))            # top
        faces.append(_face(f, [cb, ab[i + 1], ab[i]]))            # bottom
        faces.append(_face(f, [ab[i], ab[i + 1], at[i + 1], at[i]]))  # outer wall
    faces.append(_face(f, [cb, ab[0], at[0], ct]))               # radial side @a0
    faces.append(_face(f, [cb, ct, at[-1], ab[-1]]))             # radial side @a1
    return _surface_model(f, faces)


def main():
    cfg = MarkerConfig(
        diameter_m=2 * R_IN, wall_thickness_m=WALL, height_m=H,
        spatial=SpatialConfig(project_name="Thumbnail", site_name="Tomt",
                              building_name="Bygg", storeys=[{"name": "Ref", "elevation": 0.0}]),
    )
    f, project, owner, body_ctx = new_file(cfg)   # georef off -> no MapConversion
    storey, placement = add_spatial(f, project, owner, cfg)
    related = []

    # ── standard basepoint ring marker (gold) + north arrow (teal) ──
    ring = build_cylinder_mesh(f, 0, 0, 0, H, R_OUT, r_in=R_IN)
    f.create_entity("IfcStyledItem", Item=ring, Styles=[make_surface_style(f, (0.90, 0.60, 0.20))])
    arrow = build_north_arrow_mesh(f, 0, 0, 0, H, R_OUT)
    f.create_entity("IfcStyledItem", Item=arrow, Styles=[make_surface_style(f, (0.85, 0.13, 0.13))])  # red
    ring_items = [ring, arrow]
    # ring wall text (green, facing south)
    wch = wall_char_height(H)
    text_style = make_surface_style(f, (0.18, 0.65, 0.28))  # green
    for line, frac in [("Lokalt nullpunkt", 0.66), ("Skiplum", 0.34)]:
        tm = build_voxel_text_on_cylinder(f, 0, 0, H * frac, line, R_OUT + 0.02,
                                          char_height=wch, voxel_depth=0.04, face_compass_deg=180.0)
        if tm is not None:
            f.create_entity("IfcStyledItem", Item=tm, Styles=[text_style])
            ring_items.append(tm)
    ring_rep = f.create_entity("IfcShapeRepresentation", ContextOfItems=body_ctx,
                               RepresentationIdentifier="Body", RepresentationType="SurfaceModel",
                               Items=ring_items)
    ring_elem = f.create_entity(
        "IfcGeographicElement", GlobalId=stable_guid("thumb:ring"), OwnerHistory=owner,
        Name="Basepoint-markør", ObjectType="Skiplum prosjektmarkør", ObjectPlacement=placement,
        Representation=f.create_entity("IfcProductDefinitionShape", Representations=[ring_rep]),
        PredefinedType="USERDEFINED")
    related.append(ring_elem)

    # ── 20 colored pie wedges + voxel labels (one exploded) ──
    for i, label in enumerate(LABELS):
        a0, a1 = i * WEDGE, (i + 1) * WEDGE
        ca = (a0 + a1) / 2.0
        ox, oy = EXPLODE if i == 0 else (0.0, 0.0)

        r, g, b = colorsys.hsv_to_rgb(i / N, 0.62, 0.95)
        sector = build_sector(f, ox, oy, 0.0, H, R_IN, a0, a1)
        f.create_entity("IfcStyledItem", Item=sector, Styles=[make_surface_style(f, (r, g, b))])
        items = [sector]

        # label: voxel text on top, centred at ~0.6R along the wedge centre angle
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        txt_rgb = (0.05, 0.05, 0.05) if lum > 0.6 else (1.0, 1.0, 1.0)
        tr = R_IN * 0.60
        txt = build_voxel_text_flat(
            f, ox + tr * math.cos(ca), oy + tr * math.sin(ca), H, label,
            angle=ca, char_height=0.95, voxel_thickness=0.12)
        if txt is not None:
            f.create_entity("IfcStyledItem", Item=txt, Styles=[make_surface_style(f, txt_rgb)])
            items.append(txt)

        rep = f.create_entity("IfcShapeRepresentation", ContextOfItems=body_ctx,
                              RepresentationIdentifier="Body", RepresentationType="SurfaceModel",
                              Items=items)
        elem = f.create_entity(
            "IfcGeographicElement", GlobalId=stable_guid(f"thumb:slice:{i}"), OwnerHistory=owner,
            Name=label, ObjectType=f"Fagsektor - {label}", ObjectPlacement=placement,
            Representation=f.create_entity("IfcProductDefinitionShape", Representations=[rep]),
            PredefinedType="USERDEFINED")
        related.append(elem)

    f.create_entity("IfcRelContainedInSpatialStructure", GlobalId=stable_guid("thumb:contains"),
                    OwnerHistory=owner, RelatingStructure=storey, RelatedElements=related)

    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "thumbnail_basepoint_pie.ifc")
    f.write(out)
    print(f"Wrote {out} — {N} wedges + ring, exploded slice: {LABELS[0]}")


if __name__ == "__main__":
    main()
