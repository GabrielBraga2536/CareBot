#!/usr/bin/env python3
"""
Suporte LIDAR — CareBot/OmniCare. Gera a montagem 3D (STEP AP214 com estrutura de montagem,
que o Inventor abre como .iam) + STEP de cada peça + STL de pré-visualização.

Peças (MDF 6 mm, corte a laser — mesmas cotas do suporte_lidar.dwg):
  - Placa suporte LIDAR A: 150 x 91, arco embaixo, rasgo de meia-madeira subindo do topo do arco.
  - Placa suporte LIDAR B: igual, rasgo de meia-madeira descendo do topo. Cruza com A em "+".
  - Plataforma LIDAR: 119,9 x 119,9, apoia no degrau de 73 mm; entalhes de 10 mm abraçam o degrau de 84,9 mm.
  - (referência) Chapa base com rodas, lida do chapeado_base_corte.dxf: as abas 15 x 6 entram nos rasgos 15 x 5,8.

Rodar:  python3 gerar_suporte_lidar.py [caminho_base.dxf]
Só usa numpy (+ scripts da skill para DXF/STL). Cotas em mm. Origem = canto inferior esquerdo da base,
Z = 0 na face de cima da base (a base ocupa Z -6..0).
"""
import math
import os
import sys
import datetime

import numpy as np

SKILL = os.environ.get("CAREBOT_SCRIPTS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts"))
sys.path.insert(0, SKILL)

# ------------------------------------------------------------------ parâmetros (mm)
ESP_MDF = 6.0            # espessura das chapas
# placas verticais (medidas no suporte_lidar.dwg)
LARG_PLACA = 150.0       # largura total
ALT_PLACA = 91.0         # altura total, incluindo as abas
LARG_ABA = 15.0          # aba inferior que entra na base
ALT_ABA = 6.0            # = espessura da base
X_ARCO_INI = 35.0        # o arco corta a borda inferior (y = ALT_ABA) entre 35 e 115
R_ARCO = 41.6667         # raio do arco (centro abaixo da borda, apex em y = 36)
Y_CENTRO_ARCO = -5.6667
LARG_RASGO = 5.9         # rasgo de meia-madeira (igual ao DWG)
Y_MEIO_RASGO = 47.0      # as duas placas se encontram nesta altura
DEGRAUS = [(15.0, 84.9), (25.0, 73.0), (35.0, 58.0)]   # (x de onde o degrau começa, altura) a partir de cada canto
# plataforma do LIDAR
LADO_PLAT = 119.9
R_CANTO_PLAT = 6.1
ENTALHE_LARG = 5.9
ENTALHE_PROF = 10.0
FURO_LIDAR = 2.5         # 7 furos Ø2,5 (4 em quadrado de 43 + 3 em triângulo)
FUROS_PLAT = [(21.5, 21.5), (-21.5, 21.5), (-21.5, -21.5), (21.5, -21.5), (16.0, 3.0), (-16.0, 3.0), (0.0, -11.0)]
# posição na base (chapeado_base_corte.dxf): centro do furo Ø80 e rasgos em cruz a ±67,5
CENTRO_BASE = (200.0, 260.0)
Z_PLATAFORMA = 73.0 - ALT_ABA   # face de baixo da plataforma (apoia no degrau de 73 mm)

# ------------------------------------------------------------------ perfis 2D
# segmento: ('L', p0, p1) ou ('A', p0, p1, centro, r, ccw); laço fechado = lista de segmentos
def poly_loop(pts):
    return [('L', pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]


def arc_seg(p0, p1, c, r, ccw):
    return ('A', p0, p1, c, r, ccw)


def perfil_placa(rasgo_em_cima):
    """Contorno CCW da placa vertical (x 0..150, y 0..91)."""
    cx = LARG_PLACA / 2
    c = (cx, Y_CENTRO_ARCO)
    yb = ALT_ABA
    xa0, xa1 = X_ARCO_INI, LARG_PLACA - X_ARCO_INI
    h = LARG_RASGO / 2
    segs = []

    def L(*pts):
        for a, b in zip(pts[:-1], pts[1:]):
            segs.append(('L', a, b))

    L((0, 0), (LARG_ABA, 0), (LARG_ABA, yb), (xa0, yb))
    if rasgo_em_cima:
        segs.append(arc_seg((xa0, yb), (xa1, yb), c, R_ARCO, False))
    else:
        ys = Y_CENTRO_ARCO + math.sqrt(R_ARCO ** 2 - h ** 2)
        segs.append(arc_seg((xa0, yb), (cx - h, ys), c, R_ARCO, False))
        L((cx - h, ys), (cx - h, Y_MEIO_RASGO), (cx + h, Y_MEIO_RASGO), (cx + h, ys))
        segs.append(arc_seg((cx + h, ys), (xa1, yb), c, R_ARCO, False))
    W = LARG_PLACA
    top = [(W, ALT_PLACA)]
    for x, y in DEGRAUS:                       # lado direito descendo
        top += [(W - x, top[-1][1]), (W - x, y)]
    yrec = DEGRAUS[-1][1]
    mid = []
    if rasgo_em_cima:
        mid = [(cx + h, yrec), (cx + h, Y_MEIO_RASGO), (cx - h, Y_MEIO_RASGO), (cx - h, yrec)]
    left = []
    for x, y in reversed(DEGRAUS):             # lado esquerdo subindo
        left += [(x, y)]
        nxt = [d for d in DEGRAUS if d[0] < x]
        left += [(x, nxt[-1][1] if nxt else ALT_PLACA)]
    left = [(x, y) for x, y in left]
    pts_top = top + mid + left + [(0, ALT_PLACA)]
    L((xa1, yb), (W - LARG_ABA, yb), (W - LARG_ABA, 0), (W, 0), *pts_top, (0, 0))
    # remove segmentos de comprimento zero
    return [s for s in segs if math.dist(s[1], s[2]) > 1e-9]


def perfil_plataforma():
    a = LADO_PLAT / 2
    r = R_CANTO_PLAT
    h = ENTALHE_LARG / 2
    d = a - ENTALHE_PROF
    segs = []

    def L(*pts):
        for p, q in zip(pts[:-1], pts[1:]):
            segs.append(('L', p, q))

    # começa no canto inferior esquerdo, vai CCW
    L((-a + r, -a), (-h, -a), (-h, -d), (h, -d), (h, -a), (a - r, -a))
    segs.append(arc_seg((a - r, -a), (a, -a + r), (a - r, -a + r), r, True))
    L((a, -a + r), (a, -h), (d, -h), (d, h), (a, h), (a, a - r))
    segs.append(arc_seg((a, a - r), (a - r, a), (a - r, a - r), r, True))
    L((a - r, a), (h, a), (h, d), (-h, d), (-h, a), (-a + r, a))
    segs.append(arc_seg((-a + r, a), (-a, a - r), (-a + r, a - r), r, True))
    L((-a, a - r), (-a, h), (-d, h), (-d, -h), (-a, -h), (-a, -a + r))
    segs.append(arc_seg((-a, -a + r), (-a + r, -a), (-a + r, -a + r), r, True))
    loops = [segs] + [[('C', p, FURO_LIDAR / 2)] for p in FUROS_PLAT]
    return loops


# ------------------------------------------------------------------ base a partir do DXF
def _bulge_seg(p0, p1, b):
    th = 4 * math.atan(b)
    ch = math.dist(p0, p1)
    r = ch / (2 * math.sin(abs(th) / 2))
    mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
    dx, dy = (p1[0] - p0[0]) / ch, (p1[1] - p0[1]) / ch
    s = math.sqrt(max(r * r - (ch / 2) ** 2, 0.0))
    sgn = 1 if (b > 0) == (abs(th) < math.pi) else -1
    c = (mx - dy * s * sgn, my + dx * s * sgn)
    return ('A', p0, p1, c, r, b > 0)


def perfil_base(dxf_path, alvo=(400.0, 520.0), com_furo80=True):
    import dxf_tools as dt
    g = dt.read_dxf(dxf_path)['geoms']
    segs, circles = [], []
    for e in g:
        k = e['kind']
        if k == 'poly':
            v = e['verts']
            n = len(v)
            rng = range(n if e.get('closed') else n - 1)
            for i in rng:
                p0, p1, b = v[i][:2], v[(i + 1) % n][:2], v[i][2]
                if math.dist(p0, p1) < 1e-9:
                    continue
                segs.append(_bulge_seg(p0, p1, b) if abs(b) > 1e-9 else ('L', p0, p1))
        elif k == 'line':
            segs.append(('L', tuple(e['pts'][0][:2]), tuple(e['pts'][1][:2])))
        elif k == 'arc':
            c, r = e['c'], e['r']
            a0, a1 = math.radians(e['a0']), math.radians(e['a1'])
            segs.append(('A', (c[0] + r * math.cos(a0), c[1] + r * math.sin(a0)),
                         (c[0] + r * math.cos(a1), c[1] + r * math.sin(a1)), c, r, True))
        elif k == 'circle':
            circles.append((e['c'][:2], e['r']))
    # encadeia em laços
    loops, used = [], [False] * len(segs)
    tol = 0.02
    for i in range(len(segs)):
        if used[i]:
            continue
        used[i] = True
        loop = [segs[i]]
        while math.dist(loop[-1][2], loop[0][1]) > tol:
            end = loop[-1][2]
            for j in range(len(segs)):
                if used[j]:
                    continue
                s = segs[j]
                if math.dist(s[1], end) < tol:
                    loop.append(s); used[j] = True; break
                if math.dist(s[2], end) < tol:
                    loop.append(_rev(s)); used[j] = True; break
            else:
                break
        if math.dist(loop[-1][2], loop[0][1]) <= tol:
            loops.append(loop)
    # escolhe a peça: contorno externo com caixa alvo e (se pedido) com furo Ø80 dentro
    outers = []
    for lp in loops:
        P = _sample(lp)
        xs, ys = P[:, 0], P[:, 1]
        if abs(np.ptp(xs) - alvo[0]) < 0.5 and abs(np.ptp(ys) - alvo[1]) < 0.5:
            has80 = any(abs(r - 40) < 0.1 and xs.min() < c[0] < xs.max() and ys.min() < c[1] < ys.max()
                        for c, r in circles)
            if has80 == com_furo80:
                outers.append((lp, xs.min(), ys.min(), xs.max(), ys.max()))
    lp, x0, y0, x1, y1 = outers[0]
    inside = lambda p: x0 + 0.1 < p[0] < x1 - 0.1 and y0 + 0.1 < p[1] < y1 - 0.1
    res = [lp]
    for o in loops:
        if o is lp:
            continue
        P = _sample(o)
        if all(inside(p) for p in P):
            res.append(o)
    for c, r in circles:
        if inside(c):
            res.append([('C', tuple(c), r)])
    # leva ao canto (0,0) e orienta (externo CCW, furos CW)
    res = [[_shift(s, -x0, -y0) for s in o] for o in res]
    out = []
    for i, o in enumerate(res):
        if o[0][0] == 'C':
            out.append(o); continue
        a = _area(_sample(o))
        if (i == 0) != (a > 0):
            o = [_rev(s) for s in reversed(o)]
        out.append(o)
    return out


def _rev(s):
    if s[0] == 'L':
        return ('L', s[2], s[1])
    return ('A', s[2], s[1], s[3], s[4], not s[5])


def _shift(s, dx, dy):
    t = lambda p: (p[0] + dx, p[1] + dy)
    if s[0] == 'L':
        return ('L', t(s[1]), t(s[2]))
    if s[0] == 'A':
        return ('A', t(s[1]), t(s[2]), t(s[3]), s[4], s[5])
    return ('C', t(s[1]), s[2])


def _arc_pts(s, n_per_mm=0.6):
    _, p0, p1, c, r, ccw = s
    a0 = math.atan2(p0[1] - c[1], p0[0] - c[0])
    a1 = math.atan2(p1[1] - c[1], p1[0] - c[0])
    if ccw:
        while a1 <= a0 + 1e-12: a1 += 2 * math.pi
    else:
        while a1 >= a0 - 1e-12: a1 -= 2 * math.pi
    n = max(4, int(abs(a1 - a0) * r * n_per_mm))
    return [(c[0] + r * math.cos(a0 + (a1 - a0) * k / n), c[1] + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n)]


def _sample(loop):
    pts = []
    for s in loop:
        if s[0] == 'L':
            pts.append(s[1])
        elif s[0] == 'A':
            pts += _arc_pts(s)
        else:
            c, r = s[1], s[2]
            n = max(16, int(2 * math.pi * r * 0.6))
            pts += [(c[0] + r * math.cos(-2 * math.pi * k / n), c[1] + r * math.sin(-2 * math.pi * k / n)) for k in range(n)]
    return np.array(pts, float)


def _area(P):
    x, y = P[:, 0], P[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


# ------------------------------------------------------------------ escritor STEP (AP214)
class Step:
    def __init__(self):
        self.lines = []
        self.n = 0

    def add(self, txt):
        self.n += 1
        self.lines.append(f"#{self.n}={txt};")
        return f"#{self.n}"

    @staticmethod
    def f(v):
        s = f"{v:.6f}".rstrip('0')
        return s + '0' if s.endswith('.') else s if '.' in s else s + '.'

    def pt(self, p):
        return self.add(f"CARTESIAN_POINT('',({','.join(self.f(x) for x in p)}))")

    def dir(self, d):
        return self.add(f"DIRECTION('',({','.join(self.f(x) for x in d)}))")

    def ax(self, o, z=(0, 0, 1), x=(1, 0, 0)):
        return self.add(f"AXIS2_PLACEMENT_3D('',{self.pt(o)},{self.dir(z)},{self.dir(x)})")

    def solid(self, name, loops, t):
        """B-rep exato de um perfil (laços de retas/arcos/círculos) extrudado de z=0 a z=t."""
        faces = []
        top_bounds, bot_bounds = [], []
        for li, loop in enumerate(loops):
            n = len(loop)
            vb, vt, vert = [], [], []
            for s in loop:
                p = s[1] if s[0] != 'C' else (s[1][0] + s[2], s[1][1])
                pb, pt_ = self.pt((p[0], p[1], 0.0)), self.pt((p[0], p[1], t))
                vb.append(self.add(f"VERTEX_POINT('',{pb})"))
                vt.append(self.add(f"VERTEX_POINT('',{pt_})"))
                ln = self.add(f"LINE('',{pb},{self.add(f'VECTOR(\'\',{self.dir((0, 0, 1))},1.)')})")
                vert.append(self.add(f"EDGE_CURVE('',{vb[-1]},{vt[-1]},{ln},.T.)"))
            eb, et = [], []
            for i, s in enumerate(loop):
                j = (i + 1) % n
                for z, V, E in ((0.0, vb, eb), (t, vt, et)):
                    if s[0] == 'L':
                        p0, p1 = s[1], s[2]
                        d = (p1[0] - p0[0], p1[1] - p0[1], 0.0)
                        L = math.hypot(d[0], d[1])
                        cur = self.add(f"LINE('',{self.pt((p0[0], p0[1], z))},{self.add(f'VECTOR(\'\',{self.dir((d[0]/L, d[1]/L, 0))},{self.f(L)})')})")
                        E.append(self.add(f"EDGE_CURVE('',{V[i]},{V[j]},{cur},.T.)"))
                    elif s[0] == 'A':
                        c, r, ccw = s[3], s[4], s[5]
                        cur = self.add(f"CIRCLE('',{self.ax((c[0], c[1], z))},{self.f(r)})")
                        E.append(self.add(f"EDGE_CURVE('',{V[i]},{V[j]},{cur},{'.T.' if ccw else '.F.'})"))
                    else:
                        c, r = s[1], s[2]
                        cur = self.add(f"CIRCLE('',{self.ax((c[0], c[1], z))},{self.f(r)})")
                        E.append(self.add(f"EDGE_CURVE('',{V[i]},{V[i]},{cur},.F.)"))  # furo: sentido horário
            # faces laterais
            for i, s in enumerate(loop):
                j = (i + 1) % n
                oe = [f"ORIENTED_EDGE('',*,*,{eb[i]},.T.)", f"ORIENTED_EDGE('',*,*,{vert[j]},.T.)",
                      f"ORIENTED_EDGE('',*,*,{et[i]},.F.)", f"ORIENTED_EDGE('',*,*,{vert[i]},.F.)"]
                loop_ref = self.add(f"EDGE_LOOP('',({','.join(self.add(o) for o in oe)}))")
                bnd = self.add(f"FACE_OUTER_BOUND('',{loop_ref},.T.)")
                if s[0] == 'L':
                    p0, p1 = s[1], s[2]
                    L = math.dist(p0, p1)
                    d = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L, 0.0)
                    nrm = (d[1], -d[0], 0.0)              # material à esquerda -> normal para a direita
                    srf = self.add(f"PLANE('',{self.ax((p0[0], p0[1], 0.0), nrm, d)})")
                    sense = '.T.'
                elif s[0] == 'A':
                    c, r, ccw = s[3], s[4], s[5]
                    srf = self.add(f"CYLINDRICAL_SURFACE('',{self.ax((c[0], c[1], 0.0))},{self.f(r)})")
                    sense = '.T.' if ccw else '.F.'
                else:
                    c, r = s[1], s[2]
                    srf = self.add(f"CYLINDRICAL_SURFACE('',{self.ax((c[0], c[1], 0.0))},{self.f(r)})")
                    sense = '.F.'
                faces.append(self.add(f"ADVANCED_FACE('',({bnd}),{srf},{sense})"))
            kind = 'FACE_OUTER_BOUND' if li == 0 else 'FACE_BOUND'
            tl = self.add(f"EDGE_LOOP('',({','.join(self.add(f'ORIENTED_EDGE(\'\',*,*,{e},.T.)') for e in et)}))")
            bl = self.add(f"EDGE_LOOP('',({','.join(self.add(f'ORIENTED_EDGE(\'\',*,*,{e},.F.)') for e in reversed(eb))}))")
            top_bounds.append(self.add(f"{kind}('',{tl},.T.)"))
            bot_bounds.append(self.add(f"{kind}('',{bl},.T.)"))
        faces.append(self.add(f"ADVANCED_FACE('',({','.join(top_bounds)}),{self.add(f'PLANE(\'\',{self.ax((0, 0, t))})')},.T.)"))
        faces.append(self.add(f"ADVANCED_FACE('',({','.join(bot_bounds)}),{self.add(f'PLANE(\'\',{self.ax((0, 0, 0))})')},.F.)"))
        shell = self.add(f"CLOSED_SHELL('',({','.join(faces)}))")
        return self.add(f"MANIFOLD_SOLID_BREP('{name}',{shell})")


def write_assembly(path, asm_name, parts, instances):
    """parts: {nome: (laços, espessura)}; instances: [(nome_peça, origem, eixo_z, eixo_x)]."""
    S = Step()
    actx = S.add("APPLICATION_CONTEXT('automotive design')")
    S.add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,{actx})")
    pctx = S.add(f"PRODUCT_CONTEXT('',{actx},'mechanical')")
    pdctx = S.add(f"PRODUCT_DEFINITION_CONTEXT('part definition',{actx},'design')")
    lu = S.add("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))")
    au = S.add("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))")
    su = S.add("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
    unc = S.add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-05),{lu},'distance_accuracy_value','confusion accuracy')")
    ctx = S.add(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT(({unc}))"
                f"GLOBAL_UNIT_ASSIGNED_CONTEXT(({lu},{au},{su}))REPRESENTATION_CONTEXT('Context3D','3D Context'))")

    def product(name):
        p = S.add(f"PRODUCT('{name}','{name}','',({pctx}))")
        S.add(f"PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,({p}))")
        f = S.add(f"PRODUCT_DEFINITION_FORMATION('','',{p})")
        pd = S.add(f"PRODUCT_DEFINITION('design','',{f},{pdctx})")
        pds = S.add(f"PRODUCT_DEFINITION_SHAPE('','',{pd})")
        return pd, pds

    part_info = {}
    for name, (loops, t) in parts.items():
        pd, pds = product(name)
        o = S.ax((0, 0, 0))
        brep = S.solid(name, loops, t)
        rep = S.add(f"ADVANCED_BREP_SHAPE_REPRESENTATION('{name}',({o},{brep}),{ctx})")
        S.add(f"SHAPE_DEFINITION_REPRESENTATION({pds},{rep})")
        part_info[name] = (pd, rep, o)
    apd, apds = product(asm_name)
    a_o = S.ax((0, 0, 0))
    places = [S.ax(o, z, x) for (_, o, z, x) in instances]
    arep = S.add(f"SHAPE_REPRESENTATION('{asm_name}',({','.join([a_o] + places)}),{ctx})")
    S.add(f"SHAPE_DEFINITION_REPRESENTATION({apds},{arep})")
    for k, ((name, *_), pl) in enumerate(zip(instances, places), 1):
        pd, rep, o = part_info[name]
        nauo = S.add(f"NEXT_ASSEMBLY_USAGE_OCCURRENCE('{k}','{name}:{k}','',{apd},{pd},$)")
        pds = S.add(f"PRODUCT_DEFINITION_SHAPE('','',{nauo})")
        idt = S.add(f"ITEM_DEFINED_TRANSFORMATION('','',{o},{pl})")
        rr = S.add(f"(REPRESENTATION_RELATIONSHIP('','',{rep},{arep})"
                   f"REPRESENTATION_RELATIONSHIP_WITH_TRANSFORMATION({idt})SHAPE_REPRESENTATION_RELATIONSHIP())")
        S.add(f"CONTEXT_DEPENDENT_SHAPE_REPRESENTATION({rr},{pds})")
    now = datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S')
    fname = os.path.basename(path).encode('ascii', 'replace').decode()
    head = ["ISO-10303-21;", "HEADER;", f"FILE_DESCRIPTION(('{asm_name}'),'2;1');",
            f"FILE_NAME('{fname}','{now}',('joaoc'),('FEI'),'gerar_suporte_lidar.py','carebot-cad','');",
            "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));", "ENDSEC;", "DATA;"]
    with open(path, 'w', encoding='ascii', newline='\r\n') as fh:
        fh.write("\n".join(head + S.lines + ["ENDSEC;", "END-ISO-10303-21;"]) + "\n")


# ------------------------------------------------------------------ montagem
def montagem(base_dxf=None):
    cxb, cyb = CENTRO_BASE
    t = ESP_MDF
    meio = LARG_PLACA / 2
    parts = {
        'Placa suporte LIDAR A': ([perfil_placa(rasgo_em_cima=False)], t),
        'Placa suporte LIDAR B': ([perfil_placa(rasgo_em_cima=True)], t),
        'Plataforma LIDAR': (perfil_plataforma(), t),
    }
    inst = [
        # placa A ao longo de X (rasgos 15 x 5,8 horizontais), espessura centrada em y = 260
        ('Placa suporte LIDAR A', (cxb - meio, cyb + t / 2, -ALT_ABA), (0, -1, 0), (1, 0, 0)),
        # placa B ao longo de Y, espessura centrada em x = 200
        ('Placa suporte LIDAR B', (cxb - t / 2, cyb - meio, -ALT_ABA), (1, 0, 0), (0, 1, 0)),
        ('Plataforma LIDAR', (cxb, cyb, Z_PLATAFORMA), (0, 0, 1), (1, 0, 0)),
    ]
    if base_dxf:
        parts['Chapa base (referencia)'] = (perfil_base(base_dxf), t)
        inst.append(('Chapa base (referencia)', (0, 0, -t), (0, 0, 1), (1, 0, 0)))
    return parts, inst


def _matrix(o, z, x):
    z, x = np.array(z, float), np.array(x, float)
    y = np.cross(z, x)
    R = np.c_[x, y, z]
    return R, np.array(o, float)


def malha(parts, inst):
    import mesh_tools as mt
    ms = {}
    for name, (loops, t) in parts.items():
        P = [_sample(lp) for lp in loops]
        ms[name] = mt.extrude([tuple(p) for p in P[0]], [[tuple(p) for p in h] for h in P[1:]], h=t)
    out = []
    for name, o, z, x in inst:
        R, T = _matrix(o, z, x)
        m = ms[name]
        out.append((name, mt.Mesh(m.v @ R.T + T, m.f.copy())))
    return out


if __name__ == '__main__':
    import mesh_tools as mt
    base = sys.argv[1] if len(sys.argv) > 1 else None
    outdir = sys.argv[2] if len(sys.argv) > 2 else '.'
    os.makedirs(outdir, exist_ok=True)
    parts, inst = montagem(base)
    sup_parts = {k: v for k, v in parts.items() if 'base' not in k}
    sup_inst = [i for i in inst if 'base' not in i[0]]
    write_assembly(os.path.join(outdir, 'Suporte LIDAR.stp'), 'Suporte LIDAR', sup_parts, sup_inst)
    if base:
        write_assembly(os.path.join(outdir, 'Suporte LIDAR na base.stp'), 'Suporte LIDAR na base', parts, inst)
    for name, val in sup_parts.items():
        write_assembly(os.path.join(outdir, f'{name}.stp'), name, {name: val}, [(name, (0, 0, 0), (0, 0, 1), (1, 0, 0))])
    ms = malha(parts, inst)
    for name, m in ms:
        print(f"{name}: arestas abertas/não-manifold = {m.edge_check()}  vol = {m.volume()/1000:.1f} cm3  bbox = {np.round(m.bbox(),2).tolist()}")
    allm = mt.combine(*[m for _, m in ms])
    allm.save_stl(os.path.join(outdir, 'Suporte LIDAR na base.stl') if base else os.path.join(outdir, 'Suporte LIDAR.stl'))
    mt.combine(*[m for n, m in ms if 'base' not in n]).save_stl(os.path.join(outdir, 'Suporte LIDAR.stl'))
