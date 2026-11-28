"""Generate simple, dimensionally faithful STEP models for footprints whose
KiCad library models are missing (KiCad 10 ships none for these).

Each model is a set of coloured convex Z-prisms (boxes / octagons) written as
AP214 B-rep solids. Coordinates are KiCad 3D-model coordinates: X right,
Y = -footprint_y (model Y points "up" the footprint), Z up from the board top, mm.

Run with KiCad's python:  python.exe -I gen_models.py
"""
import math, os

HERE = os.path.dirname(os.path.abspath(__file__))

SILVER = (0.80, 0.80, 0.82)
TIN = (0.85, 0.85, 0.85)
GOLD = (0.85, 0.70, 0.30)
BLACK = (0.10, 0.10, 0.10)
DARK = (0.18, 0.18, 0.20)
IVORY = (0.93, 0.90, 0.80)
FUSE_YEL = (0.78, 0.70, 0.22)


def box(x0, x1, y0, y1, z0, z1, color):
    """Box given in FOOTPRINT coords (y down); converted to model coords here."""
    ya, yb = sorted((-y0, -y1))
    return ([(x0, ya), (x1, ya), (x1, yb), (x0, yb)], z0, z1, color)


def octagon(cx, cy, r, z0, z1, color):
    return ngon(cx, cy, r, 8, z0, z1, color, phase=22.5)


def ngon(cx, cy, r, n, z0, z1, color, phase=0.0):
    """Regular n-gon prism (n=40 reads as a cylinder). Footprint coords in."""
    cy = -cy
    pts = [(cx + r * math.cos(math.radians(phase + 360.0 * i / n)),
            cy + r * math.sin(math.radians(phase + 360.0 * i / n))) for i in range(n)]
    return (pts, z0, z1, color)


def chamfered_square(half, ch, z0, z1, color):
    """Centred square with 45-degree corner chamfers (convex octagon)."""
    h, c = half, half - ch
    pts = [(-c, -h), (c, -h), (h, -c), (h, c), (c, h), (-c, h), (-h, c), (-h, -c)]
    return (pts, z0, z1, color)


class Step:
    def __init__(self):
        self.lines, self.n = [], 0

    def add(self, s):
        self.n += 1
        self.lines.append(f"#{self.n} = {s};")
        return self.n

    @staticmethod
    def f(v):
        return f"{v:.6f}"

    def pt(self, p):
        return self.add(f"CARTESIAN_POINT('',({','.join(self.f(c) for c in p)}))")

    def dir(self, d):
        return self.add(f"DIRECTION('',({','.join(self.f(c) for c in d)}))")


def norm(v):
    l = math.sqrt(sum(c * c for c in v))
    return tuple(c / l for c in v), l


def write_step(path, name, prisms):
    s = Step()
    app = s.add("APPLICATION_CONTEXT('automotive design')")
    s.add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#{app})")
    pc = s.add(f"PRODUCT_CONTEXT('',#{app},'mechanical')")
    prod = s.add(f"PRODUCT('{name}','{name}','',(#{pc}))")
    s.add(f"PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,(#{prod}))")
    pdf = s.add(f"PRODUCT_DEFINITION_FORMATION('','',#{prod})")
    pdc = s.add(f"PRODUCT_DEFINITION_CONTEXT('part definition',#{app},'design')")
    pd = s.add(f"PRODUCT_DEFINITION('design','',#{pdf},#{pdc})")
    pds = s.add(f"PRODUCT_DEFINITION_SHAPE('','',#{pd})")
    lu = s.add("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) )")
    au = s.add("( NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.) )")
    su = s.add("( NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT() )")
    unc = s.add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-07),#{lu},'distance_accuracy_value','confusion accuracy')")
    ctx = s.add(f"( GEOMETRIC_REPRESENTATION_CONTEXT(3) GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#{unc})) "
                f"GLOBAL_UNIT_ASSIGNED_CONTEXT((#{lu},#{au},#{su})) REPRESENTATION_CONTEXT('Context #1','3D Context with UNIT and UNCERTAINTY') )")
    origin = s.add(f"AXIS2_PLACEMENT_3D('',#{s.pt((0,0,0))},#{s.dir((0,0,1))},#{s.dir((1,0,0))})")

    solids, styled = [], []
    for k, (poly, z0, z1, color) in enumerate(prisms):
        n = len(poly)
        B = [(x, y, z0) for x, y in poly]
        T = [(x, y, z1) for x, y in poly]
        VB = [s.add(f"VERTEX_POINT('',#{s.pt(p)})") for p in B]
        VT = [s.add(f"VERTEX_POINT('',#{s.pt(p)})") for p in T]

        def edge(pa, pb, va, vb):
            d, l = norm(tuple(b - a for a, b in zip(pa, pb)))
            vec = s.add(f"VECTOR('',#{s.dir(d)},{s.f(l)})")
            line = s.add(f"LINE('',#{s.pt(pa)},#{vec})")
            return s.add(f"EDGE_CURVE('',#{va},#{vb},#{line},.T.)")

        EB = [edge(B[i], B[(i + 1) % n], VB[i], VB[(i + 1) % n]) for i in range(n)]
        ET = [edge(T[i], T[(i + 1) % n], VT[i], VT[(i + 1) % n]) for i in range(n)]
        EV = [edge(B[i], T[i], VB[i], VT[i]) for i in range(n)]

        def oe(e, sense):
            return s.add(f"ORIENTED_EDGE('',*,*,#{e},{'.T.' if sense else '.F.'})")

        def face(oes, loc, nrm, ref):
            loop = s.add(f"EDGE_LOOP('',({','.join('#%d' % o for o in oes)}))")
            bound = s.add(f"FACE_OUTER_BOUND('',#{loop},.T.)")
            ax = s.add(f"AXIS2_PLACEMENT_3D('',#{s.pt(loc)},#{s.dir(nrm)},#{s.dir(ref)})")
            pl = s.add(f"PLANE('',#{ax})")
            return s.add(f"ADVANCED_FACE('',(#{bound}),#{pl},.T.)")

        faces = []
        # top (+z): CCW seen from above
        faces.append(face([oe(ET[i], True) for i in range(n)], T[0], (0, 0, 1),
                          norm(tuple(b - a for a, b in zip(T[0], T[1])))[0]))
        # bottom (-z): reversed order
        faces.append(face([oe(EB[i], False) for i in reversed(range(n))], B[0], (0, 0, -1),
                          norm(tuple(b - a for a, b in zip(B[0], B[1])))[0]))
        for i in range(n):
            j = (i + 1) % n
            (dx, dy, _), _ = norm(tuple(b - a for a, b in zip(B[i], B[j])))
            faces.append(face([oe(EB[i], True), oe(EV[j], True), oe(ET[i], False), oe(EV[i], False)],
                              B[i], (dy, -dx, 0), (dx, dy, 0)))
        shell = s.add(f"CLOSED_SHELL('',({','.join('#%d' % f for f in faces)}))")
        solid = s.add(f"MANIFOLD_SOLID_BREP('{name}_{k}',#{shell})")
        solids.append(solid)
        col = s.add(f"COLOUR_RGB('',{s.f(color[0])},{s.f(color[1])},{s.f(color[2])})")
        fasc = s.add(f"FILL_AREA_STYLE_COLOUR('',#{col})")
        fas = s.add(f"FILL_AREA_STYLE('',(#{fasc}))")
        ssfa = s.add(f"SURFACE_STYLE_FILL_AREA(#{fas})")
        sss = s.add(f"SURFACE_SIDE_STYLE('',(#{ssfa}))")
        ssu = s.add(f"SURFACE_STYLE_USAGE(.BOTH.,#{sss})")
        psa = s.add(f"PRESENTATION_STYLE_ASSIGNMENT((#{ssu}))")
        styled.append(s.add(f"STYLED_ITEM('color',(#{psa}),#{solid})"))

    rep = s.add(f"ADVANCED_BREP_SHAPE_REPRESENTATION('{name}',(#{origin},{','.join('#%d' % x for x in solids)}),#{ctx})")
    s.add(f"SHAPE_DEFINITION_REPRESENTATION(#{pds},#{rep})")
    s.add(f"MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',({','.join('#%d' % x for x in styled)}),#{ctx})")

    with open(path, "w", newline="\n") as fh:
        fh.write("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('Generated simplified model'),'2;1');\n"
                 f"FILE_NAME('{os.path.basename(path)}','2026-11-25T00:00:00',(''),(''),'gen_models.py','','');\n"
                 "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));\nENDSEC;\nDATA;\n")
        fh.write("\n".join(s.lines))
        fh.write("\nENDSEC;\nEND-ISO-10303-21;\n")


MODELS = {}
# NOTE: the USB-C (J8) and 1812 fuse (F1) now use real models (pcb/3dmodels/vendor,
# KiCad C_1812_4532Metric). The two below are kept only as fallbacks.

# --- HRO TYPE-C-31-M-12 (top mount, 8.94 x 7.3 x 3.26, mouth at footprint +Y) ---
usb = [box(-4.47, 4.47, -3.65, 3.65, 0.0, 3.26, SILVER),
       box(-4.10, 4.10, 3.65, 3.70, 0.35, 2.91, BLACK)]          # mouth
for x, w in [(-3.25, .6), (-2.45, .6), (-1.75, .3), (-1.25, .3), (-0.75, .3), (-0.25, .3),
             (0.25, .3), (0.75, .3), (1.25, .3), (1.75, .3), (2.45, .6), (3.25, .6)]:
    usb.append(box(x - w / 2 * 0.8, x + w / 2 * 0.8, -4.4, -3.65, 0.0, 0.12, GOLD))  # SMD leads
for x in (-4.32, 4.32):
    for y0, y1 in ((-3.6, -2.66), (0.7, 1.4)):
        usb.append(box(x - 0.3, x + 0.3, y0, y1, -1.6, 0.0, SILVER))  # shell pegs
MODELS["USB_C_Receptacle_HRO_TYPE-C-31-M-12"] = usb

# --- 1812 polyfuse 4.5 x 3.2 x 1.1 ---
MODELS["Fuse_1812_4532Metric"] = [
    box(-1.75, 1.75, -1.6, 1.6, 0.0, 1.1, FUSE_YEL),
    box(-2.25, -1.75, -1.6, 1.6, 0.0, 1.1, TIN),
    box(1.75, 2.25, -1.6, 1.6, 0.0, 1.1, TIN),
]

# --- XKB TS-1187A-B-A-B 5.1 x 5.1 x 1.5 tactile switch ---
# black chamfered body, stainless cover, round black plunger (d 2.0, per fab circle),
# four gull-wing legs ending on the pads at (+-3, +-1.875)
sw = [chamfered_square(2.55, 0.9, 0.0, 0.75, BLACK),
      chamfered_square(2.45, 0.8, 0.75, 0.95, SILVER),
      ngon(0, 0, 1.25, 40, 0.95, 1.05, SILVER),                    # plunger collar
      ngon(0, 0, 1.0, 40, 1.05, 1.5, BLACK)]                       # plunger
for sx in (-1, 1):
    for sy in (-1, 1):
        y0, y1 = sorted((sy * 1.60, sy * 2.15))
        xr0, xr1 = sorted((sx * 2.55, sx * 2.70))                  # vertical part of the leg
        sw.append(box(xr0, xr1, y0, y1, 0.0, 0.55, SILVER))
        xf0, xf1 = sorted((sx * 2.55, sx * 3.35))                  # foot on the pad
        sw.append(box(xf0, xf1, y0, y1, 0.0, 0.12, SILVER))
MODELS["SW_Push_1P1T_XKB_TS-1187A"] = sw

# --- JST VH S2P-VH side entry: 7.86 W x 13.9 D (LCSC data), ~9.5 H (estimated) ---
# Hollow shroud open toward footprint +Y (board edge), two 1.14 mm square pins inside,
# latch ramp on the roof, pins bent down through the board at the pads.
W0, W1, YB, YF, H = -1.95, 5.91, -0.5, 13.4, 9.5
CAV_X0, CAV_X1, CAV_Z0, CAV_Z1, CAV_Y = -1.25, 5.21, 1.2, 8.3, 4.0
vh = [box(W0, W1, YB, CAV_Y, 0.0, H, IVORY),                       # back block
      box(W0, W1, CAV_Y, YF, 0.0, CAV_Z0, IVORY),                  # floor
      box(W0, W1, CAV_Y, YF, CAV_Z1, H, IVORY),                    # roof
      box(W0, CAV_X0, CAV_Y, YF, CAV_Z0, CAV_Z1, IVORY),           # left wall
      box(CAV_X1, W1, CAV_Y, YF, CAV_Z0, CAV_Z1, IVORY),           # right wall
      box(0.6, 3.36, 9.0, 12.6, H, H + 0.6, IVORY),                # latch ramp
      box(W0 + 0.3, W1 - 0.3, CAV_Y - 0.05, CAV_Y, CAV_Z0, CAV_Z1, DARK)]  # cavity back
for px in (0.0, 3.96):
    vh.append(box(px - 0.57, px + 0.57, CAV_Y, 11.0, 3.6, 4.74, TIN))        # contact pin
    vh.append(box(px - 0.57, px + 0.57, -0.57, 0.57, -3.5, 4.74, TIN))       # leg down through PCB
    vh.append(box(px - 0.57, px + 0.57, 0.57, CAV_Y, 3.6, 4.74, TIN))        # bend inside the back block
MODELS["JST_VH_S2P-VH_1x02_P3.96mm_Horizontal"] = vh

if __name__ == "__main__":
    for name, prisms in MODELS.items():
        p = os.path.join(HERE, name + ".step")
        write_step(p, name, prisms)
        print("wrote", p, len(prisms), "solids")



# --- CUI PJ-102AH barrel jack (5.5 x 2.0 mm, 5 A), mouth toward footprint +Y ---
# Body 9.0 W x 14.4 L x 11.0 H (CUI drawing); centre-pin axis 6.5 mm above the board.
pj = [box(-4.5, 4.5, -0.7, 13.7, 0.0, 11.0, BLACK),                 # housing
      box(5.0, 6.5, 1.2, 4.8, 0.0, 6.0, TIN),                       # side switch tab
      box(-3.2, 3.2, 13.7, 13.75, 3.3, 9.7, DARK),                  # socket opening
      box(-1.0, 1.0, 13.75, 13.8, 5.5, 7.5, SILVER)]                # centre pin
for px, py in ((0.0, 0.0), (0.0, 6.0), (4.7, 3.0)):
    pj.append(box(px - 0.5, px + 0.5, py - 0.8, py + 0.8, -3.5, 0.0, TIN))   # THT legs
MODELS["BarrelJack_CUI_PJ-102AH_Horizontal"] = pj

if __name__ == "__main__":
    write_step(os.path.join(HERE, "BarrelJack_CUI_PJ-102AH_Horizontal.step"),
               "BarrelJack_CUI_PJ-102AH_Horizontal", pj)
