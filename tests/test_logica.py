from datetime import date, datetime

import pytest

from app.modulos import calculos as C
from app.modulos import fechas as F
from app.modulos import habla as H
from app.modulos import traductor as T


@pytest.mark.parametrize("expr,esperado", [("(3+4)*2", "14"), ("2^10", "1.024"), ("10/4", "2,5"), ("2+2", "4")])
def test_calculadora(expr, esperado):
    assert esperado in str(C.calcular(expr))


@pytest.mark.parametrize("expr", ["__import__('os').system('x')", "9**9**9**9", "10**100000", "1/0", "2+", "()", "1e999999"])
def test_calculadora_no_ejecuta_ni_se_cuelga(expr):
    r = C.calcular(expr)
    assert "import" not in str(r or "")


def test_dias_hasta():
    r = C.dias_hasta("cuantos dias faltan para el 31 de diciembre", hoy=date(2026, 12, 4))
    assert "27 días" in r


@pytest.mark.parametrize("texto", ["cuantos dias faltan para el 31 de febrero", "dias hasta el 32 de mayo"])
def test_dias_hasta_fechas_imposibles_no_rompen(texto):
    C.dias_hasta(texto, hoy=date(2026, 12, 4))


AHORA = datetime(2026, 12, 4, 0, 44)


def test_recordatorio_en_minutos():
    r = F.interpretar("recordame en 10 minutos de tomar agua", ahora=AHORA)
    assert r["texto"] == "Tomar agua" and r["cuando"] == datetime(2026, 12, 4, 0, 54)


def test_recordatorio_manana():
    r = F.interpretar("recordame mañana a las 9 llamar a juan", ahora=AHORA)
    assert r["cuando"] == datetime(2026, 12, 5, 9, 0)


@pytest.mark.parametrize("texto", ["recordame a las 25:00 algo", "recordame el 30 de febrero algo", "recordame",
                                   "recordame en 99999999 horas algo", "recordame " + "a" * 5000])
def test_recordatorios_raros_no_rompen(texto):
    F.interpretar(texto, ahora=AHORA)


def test_siguiente_mensual_fin_de_mes():
    assert F.siguiente(datetime(2026, 1, 31, 9, 0), "mensual", 31) == datetime(2026, 2, 28, 9, 0)


def test_traductor_pide():
    assert T.pedido_de_traduccion("traducí hola como estas al inglés") == ("hola como estas", "en")
    assert T.pedido_de_traduccion("traduci") is None


def test_habla_limpia_formato_y_links():
    t = H.limpiar("**Hola** 😀 mirá https://x.com/a")
    assert "http" not in t and "*" not in t and "😀" not in t


class _IA:
    proveedor = "ollama"

    def __init__(self, falla=False):
        self.falla, self.pedidos = falla, []

    def completar_simple(self, pedido):
        self.pedidos.append(pedido)
        if self.falla:
            raise T.ErrorRed("sin IA")
        return "おはようございます"


def test_japones_prefiere_la_ia(monkeypatch):
    monkeypatch.setattr(T, "_mymemory", lambda *a: (_ for _ in ()).throw(AssertionError("no debía usar MyMemory")))
    ia = _IA()
    assert T.traducir("buenos días", ia, a="ja") == "おはようございます"
    assert "japonés" in ia.pedidos[0]


def test_japones_sin_ia_usa_mymemory(monkeypatch):
    monkeypatch.setattr(T, "_mymemory", lambda *a: "おはよう")
    assert T.traducir("buenos días", None, a="ja") == "おはよう"


def test_japones_si_la_ia_falla_cae_a_mymemory(monkeypatch):
    monkeypatch.setattr(T, "_mymemory", lambda *a: "おはよう")
    assert T.traducir("buenos días", _IA(falla=True), a="ja") == "おはよう"


def test_ingles_sigue_con_mymemory_primero(monkeypatch):
    monkeypatch.setattr(T, "_mymemory", lambda *a: "good morning")
    ia = _IA()
    assert T.traducir("buenos días", ia, a="en") == "good morning" and not ia.pedidos
