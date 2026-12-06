import json

from app import secretos
from app.config import Config


def test_config_por_defecto_es_privada_y_sin_ciudad():
    c = Config()
    assert c["reacciones"] is False and c["portapapeles"] is False
    assert c["clima_ciudad"] == "" and c["primer_arranque_hecho"] is False


def test_usuario_existente_no_ve_la_bienvenida():
    c = Config()
    d = json.loads(c.ruta.read_text())
    d.pop("primer_arranque_hecho")
    c.ruta.write_text(json.dumps(d))
    assert Config()["primer_arranque_hecho"] is True


def test_config_rota_se_respalda_y_arranca():
    c = Config()
    c.ruta.write_text("{esto no es json")
    c2 = Config()
    assert c2["asistente_nombre"]
    assert list(c.ruta.parent.glob("config.roto-*.json"))


def test_tipos_imposibles_vuelven_al_defecto():
    c = Config()
    d = json.loads(c.ruta.read_text())
    d["escala"] = "muchísimo"
    c.ruta.write_text(json.dumps(d))
    assert isinstance(Config()["escala"], (int, float))


def _dpapi_falso(monkeypatch, disponible=True):
    monkeypatch.setattr(secretos, "disponible", lambda: disponible)
    monkeypatch.setattr(secretos, "_llamar", lambda f, d: bytes(b ^ 7 for b in d))


def test_secretos_se_cifran_en_disco(monkeypatch):
    _dpapi_falso(monkeypatch)
    c = Config()
    c["ia_clave"] = "sk-secreta"
    c.guardar()
    assert "sk-secreta" not in c.ruta.read_text()
    assert Config()["ia_clave"] == "sk-secreta"


def test_secreto_ilegible_no_se_pierde(monkeypatch):
    _dpapi_falso(monkeypatch)
    c = Config()
    c["telegram_token"] = "123:abc"
    c.guardar()
    guardado = json.loads(c.ruta.read_text())["telegram_token"]

    def falla(f, d):
        raise OSError("otra PC")
    monkeypatch.setattr(secretos, "_llamar", falla)
    c2 = Config()
    assert c2["telegram_token"] == ""
    c2["nombre_usuario"] = "X"
    c2.guardar()
    assert json.loads(c2.ruta.read_text())["telegram_token"] == guardado


def test_sin_dpapi_queda_en_texto_plano(monkeypatch):
    _dpapi_falso(monkeypatch, disponible=False)
    c = Config()
    c["ia_clave"] = "plana"
    c.guardar()
    assert json.loads(c.ruta.read_text())["ia_clave"] == "plana"


def test_diagnostico_no_filtra_secretos():
    from app.diagnostico import generar
    c = Config()
    c["ia_clave"] = "sk-no-me-muestres"
    c["nombre_usuario"] = "Persona Privada"
    t = generar(c)
    assert "sk-no-me-muestres" not in t and "Persona Privada" not in t and "(configurada)" in t
