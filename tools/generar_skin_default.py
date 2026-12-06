"""
Genera la skin por defecto ("Bit", un robotito redondo) como hojas de sprites PNG,
y una copia en GIFs (assets/skins/ejemplo_gif) como ejemplo de la forma fácil.

Uso:  python tools/generar_skin_default.py
"""
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

TAM = 128          # tamaño final de cada cuadro
SS = 4             # supersampling para bordes suaves
T = TAM * SS

CUERPO = (64, 196, 196)
CUERPO_SOMBRA = (40, 150, 155)
BORDE = (24, 60, 70, 255)
CARA = (232, 250, 248, 255)
OJO = (24, 40, 48, 255)
MEJILLA = (255, 150, 160, 160)
ANTENA = (255, 190, 70, 255)
PIES = (40, 110, 120, 255)
BOCA_ADENTRO = (150, 40, 60, 255)

SALIDA = Path(__file__).resolve().parent.parent / "assets" / "skins" / "default"
ELLA = False   # versión femenina: pestañas, moño y otros colores (se activa en generar_variante_ella)


def s(v):
    return v * SS


def mezclar(c1, c2, t):
    return tuple(round(a + (b - a) * t) for a, b in zip(c1, c2)) + (255,)


def cuadro(bob=0.0, dx=0.0, ojos="abiertos", mirar=0.0, boca=0.0, boca_tipo="sonrisa",
           pies=(0, 0), extras=(), aplastar=0.0, antena_ang=0.0, cejas=None,
           tinte=None, visor=CARA, color_ojo=OJO, fase=0):
    """Dibuja un cuadro del personaje.

    extras: tuplas (tipo, parámetro): "!", "z", "pensamiento", "foco", "?", "gota",
            "vapor", "chispas", "brillo", "glitch".
    """
    im = Image.new("RGBA", (T, T), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    cuerpo, sombra = CUERPO + (255,), CUERPO_SOMBRA + (255,)
    if tinte:
        color, fuerza = tinte
        cuerpo = mezclar(CUERPO, color, fuerza)
        sombra = mezclar(CUERPO_SOMBRA, tuple(int(c * 0.75) for c in color), fuerza)

    cx, cy = 64 + dx, 70 + bob
    rx, ry = 38 + aplastar * 3, 36 - aplastar * 3

    # sombra en el piso
    d.ellipse([s(64 - 30), s(116), s(64 + 30), s(122)], fill=(0, 0, 0, 45))

    # pies
    for lado, dy in ((-1, pies[0]), (1, pies[1])):
        px, py = cx + lado * 17, 104 + dy + bob * 0.3
        d.ellipse([s(px - 10), s(py - 6), s(px + 10), s(py + 8)], fill=PIES, outline=BORDE, width=s(1) + 2)

    # antena
    ang = math.radians(antena_ang)
    base = (cx, cy - ry + 2)
    punta = (cx + math.sin(ang) * 16, cy - ry - 16 * math.cos(ang))
    d.line([s(base[0]), s(base[1]), s(punta[0]), s(punta[1])], fill=BORDE, width=s(3))
    d.ellipse([s(punta[0] - 6), s(punta[1] - 6), s(punta[0] + 6), s(punta[1] + 6)],
              fill=ANTENA, outline=BORDE, width=s(2))

    # cuerpo
    d.ellipse([s(cx - rx), s(cy - ry), s(cx + rx), s(cy + ry)], fill=cuerpo, outline=BORDE, width=s(3))
    d.chord([s(cx - rx + 4), s(cy - ry + 4), s(cx + rx - 4), s(cy + ry - 3)], start=20, end=160, fill=sombra)
    # moño (versión femenina)
    if ELLA:
        mx, my = cx + 21, cy - ry + 7
        rosa, rosa_osc = (255, 105, 160, 255), (190, 50, 110, 255)
        d.polygon([(s(mx), s(my)), (s(mx - 11), s(my - 7)), (s(mx - 11), s(my + 7))], fill=rosa, outline=rosa_osc)
        d.polygon([(s(mx), s(my)), (s(mx + 11), s(my - 7)), (s(mx + 11), s(my + 7))], fill=rosa, outline=rosa_osc)
        d.ellipse([s(mx - 3.5), s(my - 3.5), s(mx + 3.5), s(my + 3.5)], fill=rosa_osc)

    # visor
    fx, fy = cx + mirar * 4, cy - 6
    d.rounded_rectangle([s(fx - 26), s(fy - 15), s(fx + 26), s(fy + 17)],
                        radius=s(14), fill=visor, outline=BORDE, width=s(2))

    # ojos
    for i, lado in enumerate((-1, 1)):
        ex, ey = fx + lado * 11 + mirar * 3, fy - 1
        if ojos == "abiertos":
            d.ellipse([s(ex - 5), s(ey - 7), s(ex + 5), s(ey + 7)], fill=color_ojo)
            d.ellipse([s(ex - 2), s(ey - 5), s(ex + 1), s(ey - 1)], fill=(255, 255, 255, 255))
        elif ojos == "grandes":
            d.ellipse([s(ex - 7), s(ey - 9), s(ex + 7), s(ey + 9)], fill=color_ojo)
            d.ellipse([s(ex - 3), s(ey - 6), s(ex + 1), s(ey - 1)], fill=(255, 255, 255, 255))
        elif ojos == "arriba":       # mira hacia arriba, pensando
            d.ellipse([s(ex - 5), s(ey - 9), s(ex + 5), s(ey + 4)], fill=color_ojo)
            d.ellipse([s(ex), s(ey - 8), s(ex + 3), s(ey - 4)], fill=(255, 255, 255, 255))
        elif ojos == "confundidos":  # uno grande y uno chiquito
            r = 7 if i == 0 else 3
            d.ellipse([s(ex - r), s(ey - r - 1), s(ex + r), s(ey + r - 1)], fill=color_ojo)
            if r > 4:
                d.ellipse([s(ex - 3), s(ey - 6), s(ex), s(ey - 3)], fill=(255, 255, 255, 255))
        elif ojos == "entrecerrados":  # canchero / desafiante
            d.ellipse([s(ex - 5), s(ey - 3), s(ex + 5), s(ey + 7)], fill=color_ojo)
            d.rectangle([s(ex - 7), s(ey - 6), s(ex + 7), s(ey)], fill=visor)
            d.line([s(ex - 6), s(ey), s(ex + 6), s(ey)], fill=color_ojo, width=s(2))
        elif ojos == "enojados":
            d.ellipse([s(ex - 5), s(ey - 5), s(ex + 5), s(ey + 7)], fill=color_ojo)
            # párpado inclinado: tapa la parte de arriba hacia el centro de la cara
            d.polygon([(s(ex - 8), s(ey - 8)), (s(ex + 8), s(ey - 8)), (s(ex - 8 * lado), s(ey + 1))], fill=visor)
        elif ojos == "x":
            for a, b in (((-5, -5), (5, 5)), ((-5, 5), (5, -5))):
                d.line([s(ex + a[0]), s(ey + a[1]), s(ex + b[0]), s(ey + b[1])], fill=color_ojo, width=s(2) + 2)
        elif ojos == "apagados":
            d.line([s(ex - 5), s(ey + 1), s(ex + 5), s(ey + 1)], fill=color_ojo, width=s(1) + 2)
        elif ojos == "cerrados":
            d.arc([s(ex - 6), s(ey - 4), s(ex + 6), s(ey + 6)], start=200, end=340, fill=color_ojo, width=s(2))
        elif ojos == "parpadeo":
            d.line([s(ex - 5), s(ey + 1), s(ex + 5), s(ey + 1)], fill=color_ojo, width=s(2))

        # cejas
        if cejas == "enojado":   # bajan hacia el centro
            d.line([s(ex + 7 * lado), s(ey - 13), s(ex - 6 * lado), s(ey - 7)], fill=BORDE, width=s(2) + 2)
        elif cejas == "desafiante":  # una levantada
            if lado == -1:
                d.line([s(ex - 6), s(ey - 10), s(ex + 6), s(ey - 10)], fill=BORDE, width=s(2))
            else:
                d.arc([s(ex - 7), s(ey - 17), s(ex + 7), s(ey - 7)], start=200, end=340, fill=BORDE, width=s(2))
        elif cejas == "preocupado":  # suben hacia el centro
            d.line([s(ex - 6 * lado), s(ey - 10), s(ex + 6 * lado), s(ey - 14)], fill=BORDE, width=s(2))

    # pestañas (versión femenina)
    if ELLA and ojos in ("abiertos", "grandes", "arriba", "enojados", "confundidos", "entrecerrados"):
        for lado in (-1, 1):
            ex, ey = fx + lado * 11 + mirar * 3, fy - 1
            alto = 9 if ojos == "grandes" else 7
            for dx, dy, lx, ly in ((4, -alto + 1, 8, -alto - 2), (1, -alto, 3, -alto - 4)):
                d.line([s(ex + lado * dx), s(ey + dy), s(ex + lado * lx), s(ey + ly)], fill=color_ojo, width=s(1) + 1)

    # mejillas
    if ojos not in ("x", "apagados"):
        for lado in (-1, 1):
            mx = fx + lado * 20
            d.ellipse([s(mx - 4), s(fy + 6), s(mx + 4), s(fy + 10)], fill=MEJILLA)

    # boca
    bx, by = fx + mirar * 2, fy + 10
    if boca > 0.05:
        h = 2 + boca * 6
        desplaz = 3 if boca_tipo == "sonrisa_lado" else 0
        d.ellipse([s(bx - 4 - boca * 2 + desplaz), s(by - 2), s(bx + 4 + boca * 2 + desplaz), s(by + h)],
                  fill=BOCA_ADENTRO, outline=color_ojo, width=s(1) + 1)
    elif boca_tipo == "sonrisa":
        d.arc([s(bx - 5), s(by - 4), s(bx + 5), s(by + 2)], start=20, end=160, fill=color_ojo, width=s(2))
    elif boca_tipo == "sonrisa_lado":
        d.line([s(bx - 5), s(by + 1), s(bx + 2), s(by + 1)], fill=color_ojo, width=s(2))
        d.arc([s(bx - 2), s(by - 6), s(bx + 8), s(by + 2)], start=20, end=110, fill=color_ojo, width=s(2))
    elif boca_tipo == "recta":
        d.line([s(bx - 4), s(by + 1), s(bx + 4), s(by + 1)], fill=color_ojo, width=s(2))
    elif boca_tipo == "torcida":
        d.line([(s(bx - 6), s(by + 1)), (s(bx - 2), s(by - 1)), (s(bx + 2), s(by + 2)), (s(bx + 6), s(by))],
               fill=color_ojo, width=s(2), joint="curve")
    elif boca_tipo == "fruncida":
        d.arc([s(bx - 6), s(by), s(bx + 6), s(by + 8)], start=200, end=340, fill=color_ojo, width=s(2) + 2)
    elif boca_tipo == "zigzag":
        pts = [(bx - 7 + i * 2.8, by + (2 if i % 2 else -1)) for i in range(6)]
        d.line([(s(x), s(y)) for x, y in pts], fill=color_ojo, width=s(2))

    # extras
    for tipo, param in extras:
        if tipo == "!":
            ex, ey = 100 + dx, 22 + param
            d.rounded_rectangle([s(ex - 4), s(ey - 14), s(ex + 4), s(ey + 6)], radius=s(3),
                                fill=(240, 70, 70, 255), outline=BORDE, width=s(1) + 1)
            d.ellipse([s(ex - 4), s(ey + 9), s(ex + 4), s(ey + 17)], fill=(240, 70, 70, 255),
                      outline=BORDE, width=s(1) + 1)
        elif tipo == "z":
            cant, sube = param
            for i, (zx0, zy0, tam) in enumerate(((0, 0, 7), (10, -12, 9), (22, -26, 11))):
                if i > cant:
                    break
                zx, zy = 92 + zx0, 40 + zy0 + sube
                pts = [(zx, zy), (zx + tam, zy), (zx, zy + tam), (zx + tam, zy + tam)]
                d.line([(s(x), s(y)) for x, y in pts], fill=(90, 110, 200, 255), width=s(2))
        elif tipo == "pensamiento":  # burbujitas que suben
            for i, (px, py, r) in enumerate(((98, 34, 3), (106, 22, 4.5), (112, 8, 6))):
                if i >= param:
                    break
                d.ellipse([s(px - r), s(py - r), s(px + r), s(py + r)], fill=(255, 255, 255, 235),
                          outline=BORDE, width=s(1))
        elif tipo == "foco":  # lamparita: "¡ya sé!"
            lx, ly = 104, 18 + param
            for k in range(8):
                a = math.radians(k * 45)
                d.line([s(lx + math.cos(a) * 10), s(ly + math.sin(a) * 10),
                        s(lx + math.cos(a) * 13), s(ly + math.sin(a) * 13)], fill=(255, 200, 40, 255), width=s(1) + 1)
            d.ellipse([s(lx - 7), s(ly - 8), s(lx + 7), s(ly + 6)], fill=(255, 225, 80, 255), outline=BORDE, width=s(1) + 1)
            d.rectangle([s(lx - 3), s(ly + 6), s(lx + 3), s(ly + 10)], fill=(150, 150, 160, 255), outline=BORDE, width=s(1))
        elif tipo == "?":
            qx, qy = 102 + dx, 16 + param
            d.arc([s(qx - 6), s(qy - 8), s(qx + 6), s(qy + 4)], start=180, end=60, fill=(90, 110, 200, 255), width=s(3))
            d.line([s(qx + 2), s(qy + 3), s(qx), s(qy + 8)], fill=(90, 110, 200, 255), width=s(3))
            d.ellipse([s(qx - 2), s(qy + 11), s(qx + 2), s(qy + 15)], fill=(90, 110, 200, 255))
        elif tipo == "gota":  # gotita de transpiración
            gx, gy = 30 + dx, 44 + param
            d.polygon([(s(gx), s(gy - 7)), (s(gx - 4), s(gy + 1)), (s(gx + 4), s(gy + 1))], fill=(120, 190, 255, 255))
            d.ellipse([s(gx - 4), s(gy - 3), s(gx + 4), s(gy + 5)], fill=(120, 190, 255, 255))
        elif tipo == "vapor":  # humo de enojo a los costados
            for lado in (-1, 1):
                vx = 64 + lado * 46 + dx
                vy = 34 - param * 4
                for k, r in enumerate((5, 6.5, 5)):
                    ox = vx + lado * k * 4
                    oy = vy - k * 5
                    d.ellipse([s(ox - r), s(oy - r), s(ox + r), s(oy + r)], fill=(235, 235, 240, 220),
                              outline=(120, 120, 130, 255), width=s(1))
        elif tipo == "chispas":  # chispazos en la antena
            ax, ay = punta
            for k in range(4):
                a = math.radians(k * 90 + param * 45)
                p1 = (ax + math.cos(a) * 8, ay + math.sin(a) * 8)
                p2 = (ax + math.cos(a + 0.4) * 14, ay + math.sin(a + 0.4) * 14)
                p3 = (ax + math.cos(a - 0.2) * 18, ay + math.sin(a - 0.2) * 18)
                d.line([(s(p1[0]), s(p1[1])), (s(p2[0]), s(p2[1])), (s(p3[0]), s(p3[1]))],
                       fill=(255, 230, 60, 255), width=s(1) + 2)
        elif tipo == "brillo":  # destellito canchero
            bx2, by2, r = 100, 26, 5 + param * 3
            d.polygon([(s(bx2), s(by2 - r)), (s(bx2 + r * 0.3), s(by2 - r * 0.3)), (s(bx2 + r), s(by2)),
                       (s(bx2 + r * 0.3), s(by2 + r * 0.3)), (s(bx2), s(by2 + r)),
                       (s(bx2 - r * 0.3), s(by2 + r * 0.3)), (s(bx2 - r), s(by2)),
                       (s(bx2 - r * 0.3), s(by2 - r * 0.3))], fill=(255, 230, 90, 255))
        elif tipo == "glitch":  # franjas desplazadas
            for k, (yy, desp) in enumerate(((fy - 6, 4), (fy + 8, -5))):
                if (k + param) % 2 == 0:
                    franja = im.crop((int(s(fx - 26)), int(s(yy)), int(s(fx + 26)), int(s(yy + 4))))
                    im.paste(franja, (int(s(fx - 26 + desp)), int(s(yy))), franja)

    return im.resize((TAM, TAM), Image.LANCZOS)


def tira(cuadros):
    hoja = Image.new("RGBA", (TAM * len(cuadros), TAM), (0, 0, 0, 0))
    for i, c in enumerate(cuadros):
        hoja.paste(c, (i * TAM, 0))
    return hoja


def hablando(base: dict, aperturas=(0.0, 0.7, 0.3, 1.0), bobs=(-1, -2, -1, -2)):
    """Versión 'hablar' de una pose: misma cara, boca que se mueve."""
    return [cuadro(**{**base, "boca": a, "bob": base.get("bob", 0) + b}) for a, b in zip(aperturas, bobs)]


def construir_animaciones():
    an = {}
    an["idle"] = [cuadro(bob=0), cuadro(bob=-1), cuadro(bob=-2), cuadro(bob=-2, antena_ang=4),
                  cuadro(bob=-1, ojos="parpadeo"), cuadro(bob=0, antena_ang=-3)]
    an["hablar"] = hablando({}, bobs=(-1, -2, -1, -2))
    an["caminar"] = [
        cuadro(bob=-1, mirar=1, pies=(-4, 0), antena_ang=-8), cuadro(bob=-3, mirar=1, pies=(-2, 0), antena_ang=-12),
        cuadro(bob=-1, mirar=1, pies=(0, 0), antena_ang=-8), cuadro(bob=-1, mirar=1, pies=(0, -4), antena_ang=-8),
        cuadro(bob=-3, mirar=1, pies=(0, -2), antena_ang=-12), cuadro(bob=-1, mirar=1, pies=(0, 0), antena_ang=-8)]
    an["alerta"] = [
        cuadro(bob=0, ojos="grandes", boca=0.5, aplastar=1, extras=[("!", 0)]),
        cuadro(bob=-8, ojos="grandes", boca=0.9, extras=[("!", -3)], antena_ang=10),
        cuadro(bob=-12, ojos="grandes", boca=0.9, extras=[("!", -4)], antena_ang=-10),
        cuadro(bob=-6, ojos="grandes", boca=0.5, extras=[("!", -2)])]
    an["dormir"] = [
        cuadro(bob=2, ojos="cerrados", aplastar=0.6, extras=[("z", (0, 0))], antena_ang=20),
        cuadro(bob=3, ojos="cerrados", aplastar=0.8, extras=[("z", (1, -1))], antena_ang=22),
        cuadro(bob=3, ojos="cerrados", aplastar=0.8, extras=[("z", (2, -2))], antena_ang=22),
        cuadro(bob=2, ojos="cerrados", aplastar=0.6, extras=[("z", (2, -3))], antena_ang=20)]

    # --- pensando: mira arriba, burbujitas de pensamiento ---
    p = dict(ojos="arriba", boca_tipo="recta", mirar=0.5, cejas="preocupado")
    an["pensando"] = [cuadro(**p, bob=b, antena_ang=a, extras=[("pensamiento", n)])
                      for b, a, n in ((0, 6, 0), (-1, 8, 1), (-1, 10, 2), (-2, 8, 3), (-1, 6, 3), (0, 4, 3))]
    an["pensandohablar"] = [cuadro(ojos="abiertos", mirar=0.3, boca=a, bob=b, extras=[("foco", fo)])
                            for a, b, fo in ((0.0, -1, 0), (0.7, -2, -1), (0.3, -1, -2), (1.0, -2, -1))]

    # --- tonto: confundido, ojos desparejos, "?" y gotita ---
    t = dict(ojos="confundidos", boca_tipo="torcida", antena_ang=30, cejas="preocupado")
    an["tonto"] = [cuadro(**t, bob=b, dx=x, extras=[("?", q), ("gota", g)])
                   for b, x, q, g in ((0, 0, 0, 0), (-1, 1, -2, 1), (-1, 2, -3, 2), (0, 1, -2, 3), (-1, -1, 0, 4), (0, -1, 1, 0))]
    an["tontohablar"] = [cuadro(**{**t, "boca": a}, bob=b, extras=[("?", q), ("gota", g)])
                         for a, b, q, g in ((0.0, -1, 0, 0), (0.6, -2, -2, 2), (0.3, -1, -3, 3), (0.9, -2, -1, 4))]

    # --- desafiante: canchero, ceja levantada, sonrisa de costado, destello ---
    de = dict(ojos="entrecerrados", boca_tipo="sonrisa_lado", cejas="desafiante", mirar=0.4)
    an["desafiante"] = [cuadro(**de, bob=b, antena_ang=a, extras=[("brillo", br)] if br >= 0 else [])
                        for b, a, br in ((0, -4, -1), (-1, -6, 0), (-1, -6, 1), (-1, -4, 0), (0, -2, -1), (0, -3, -1))]
    an["desafiantehablar"] = [cuadro(**{**de, "boca": a}, bob=b, extras=[("brillo", br)] if br >= 0 else [])
                              for a, b, br in ((0.0, -1, 0), (0.6, -2, 1), (0.3, -1, -1), (0.9, -2, 0))]

    # --- error grave: gris, visor rojo, ojos en X, chispas, glitch ---
    eg = dict(ojos="x", boca_tipo="zigzag", tinte=((130, 130, 140), 0.7), visor=(60, 20, 30, 255),
              color_ojo=(255, 80, 80, 255), antena_ang=-25)
    an["errorgrave"] = [cuadro(**{**eg, "ojos": o}, dx=x, bob=1, aplastar=0.4,
                               extras=[("chispas", k), ("glitch", k)])
                        for o, x, k in (("x", 0, 0), ("x", 2, 1), ("apagados", -2, 0), ("x", 0, 1), ("x", 3, 0), ("apagados", 0, 1))]
    an["errorgravehablar"] = [cuadro(**{**eg, "boca": a}, dx=x, bob=1, extras=[("chispas", k), ("glitch", k)])
                              for a, x, k in ((0.2, 0, 0), (0.8, 2, 1), (0.4, -2, 0), (1.0, 1, 1))]

    # --- enojado: rojo, cejas fruncidas, humo, tiembla ---
    en = dict(ojos="enojados", boca_tipo="fruncida", cejas="enojado", tinte=((235, 80, 70), 0.75), aplastar=0.6)
    an["enojado"] = [cuadro(**en, dx=x, bob=1, extras=[("vapor", v)], antena_ang=a)
                     for x, v, a in ((-2, 0, -5), (2, 1, 5), (-2, 2, -5), (2, 3, 5), (-1, 1, -3), (1, 2, 3))]
    an["enojadohablar"] = [cuadro(**{**en, "boca": a}, dx=x, bob=0, extras=[("vapor", v)])
                           for a, x, v in ((0.5, -2, 0), (1.0, 2, 1), (0.6, -2, 2), (1.0, 2, 3))]
    return an


FPS = {"idle": 4, "hablar": 8, "caminar": 10, "alerta": 8, "dormir": 2,
       "pensando": 4, "pensandohablar": 8, "tonto": 4, "tontohablar": 8,
       "desafiante": 4, "desafiantehablar": 8, "errorgrave": 8, "errorgravehablar": 10,
       "enojado": 10, "enojadohablar": 10}

NOMBRES_GIF = {"idle": "quieto"}  # el resto se llama igual que la animación


def guardar_gif(cuadros, ruta, duracion_ms):
    """GIF con fondo transparente (los GIF solo tienen transparencia total o nada)."""
    convertidos = []
    for c in cuadros:
        alfa = c.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
        rgb = Image.new("RGB", c.size, (0, 0, 0))
        rgb.paste(c.convert("RGB"), mask=alfa)
        p = rgb.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
        p.putpalette(p.getpalette()[:255 * 3] + [255, 0, 255])  # índice 255 = transparente
        p.paste(255, mask=alfa.point(lambda a: 255 - a))
        convertidos.append(p)
    convertidos[0].save(ruta, save_all=True, append_images=convertidos[1:], duration=duracion_ms,
                        loop=0, disposal=2, transparency=255, optimize=False)


def generar_variante_ella():
    """Bit en versión femenina ("bita"): misma estructura, otro color, pestañas y moño."""
    global ELLA, CUERPO, CUERPO_SOMBRA, PIES
    guardado = (ELLA, CUERPO, CUERPO_SOMBRA, PIES)
    ELLA, CUERPO, CUERPO_SOMBRA, PIES = True, (176, 140, 230), (140, 104, 196), (104, 72, 160, 255)
    try:
        destino = SALIDA.parent / "bita"
        destino.mkdir(parents=True, exist_ok=True)
        for viejo in destino.glob("*.png"):
            viejo.unlink()
        animaciones = construir_animaciones()
        skin = {"nombre": "Bit (versión ella)", "autor": "Asistente Virtual", "ancho_cuadro": TAM, "alto_cuadro": TAM,
                "mira_a_la_derecha": True, "icono": "icono.png", "animaciones": {}}
        for nombre, cuadros in animaciones.items():
            tira(cuadros).save(destino / f"{nombre}.png")
            skin["animaciones"][nombre] = {"archivo": f"{nombre}.png", "cuadros": len(cuadros),
                                           "fps": FPS[nombre], "loop": True}
        animaciones["idle"][0].resize((64, 64), Image.LANCZOS).save(destino / "icono.png")
        (destino / "skin.json").write_text(json.dumps(skin, indent=2, ensure_ascii=False), encoding="utf-8")
        filas = list(animaciones.items())
        muestra = Image.new("RGBA", (TAM * 6 + 150, TAM * len(filas)), (245, 245, 245, 255))
        dm = ImageDraw.Draw(muestra)
        for i, (nombre, cuadros) in enumerate(filas):
            dm.text((8, i * TAM + TAM // 2 - 6), nombre, fill=(30, 30, 30, 255))
            for j, c in enumerate(cuadros[:6]):
                muestra.paste(c, (150 + j * TAM, i * TAM), c)
        muestra.save(SALIDA.parent.parent.parent / "docs" / "muestra_animaciones_bita.png")
        print(f"Versión femenina generada en {destino}")
    finally:
        ELLA, CUERPO, CUERPO_SOMBRA, PIES = guardado


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    for viejo in SALIDA.glob("*.png"):
        viejo.unlink()
    animaciones = construir_animaciones()

    skin = {"nombre": "Bit (por defecto)", "autor": "Asistente Virtual",
            "ancho_cuadro": TAM, "alto_cuadro": TAM, "mira_a_la_derecha": True,
            "icono": "icono.png", "animaciones": {}}
    for nombre, cuadros in animaciones.items():
        tira(cuadros).save(SALIDA / f"{nombre}.png")
        skin["animaciones"][nombre] = {"archivo": f"{nombre}.png", "cuadros": len(cuadros),
                                       "fps": FPS[nombre], "loop": True}
    animaciones["idle"][0].resize((64, 64), Image.LANCZOS).save(SALIDA / "icono.png")
    (SALIDA / "skin.json").write_text(json.dumps(skin, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Skin generada en {SALIDA}")

    generar_variante_ella()

    carpeta_gif = SALIDA.parent / "ejemplo_gif"
    carpeta_gif.mkdir(parents=True, exist_ok=True)
    for viejo in carpeta_gif.glob("*.gif"):
        viejo.unlink()
    for nombre, cuadros in animaciones.items():
        guardar_gif(cuadros, carpeta_gif / f"{NOMBRES_GIF.get(nombre, nombre)}.gif", int(1000 / FPS[nombre]))
    print(f"Ejemplo en GIF generado en {carpeta_gif}")

    # hoja de muestra con todas las animaciones (para revisar rápido)
    filas = list(animaciones.items())
    muestra = Image.new("RGBA", (TAM * 6 + 150, TAM * len(filas)), (245, 245, 245, 255))
    dm = ImageDraw.Draw(muestra)
    for i, (nombre, cuadros) in enumerate(filas):
        dm.text((8, i * TAM + TAM // 2 - 6), nombre, fill=(30, 30, 30, 255))
        for j, c in enumerate(cuadros[:6]):
            muestra.paste(c, (150 + j * TAM, i * TAM), c)
    muestra.save(SALIDA.parent.parent.parent / "docs" / "muestra_animaciones.png")


if __name__ == "__main__":
    main()
