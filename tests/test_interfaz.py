"""Pruebas de pantalla (Qt sin ventana real)."""
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication


def esperar(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def test_bienvenida_guiada(qapp):
    from app.asistente import Asistente
    visto = {}

    def conducir():
        d = QApplication.activeModalWidget()
        visto["tipo"] = type(d).__name__ if d else None
        if d is None:
            return
        d.tu_nombre.setText("  Lucas  ")
        d.mi_nombre.setText("Ini Miney")
        d.es_mujer.setChecked(True)
        d.ciudad.setText("Rosario, Santa Fe")
        visto["skin"] = d.combo_skin.currentText()
        for _ in range(4):
            d._siguiente()

    QTimer.singleShot(1200, conducir)
    a = Asistente(qapp)
    a.config["ia_proveedor"] = "ninguno"
    esperar(2500)
    c = a.config
    assert visto["tipo"] == "Bienvenida" and visto["skin"] == "bita"
    assert c["nombre_usuario"] == "Lucas" and c["asistente_nombre"] == "Ini Miney"
    assert c["asistente_genero"] == "mujer" and c["clima_ciudad"] == "Rosario, Santa Fe"
    assert c["primer_arranque_hecho"] is True
    assert c["reacciones"] is False and c["portapapeles"] is False   # lo que mira la PC arranca apagado


def test_skins_incluidas_cargan(qapp):
    from app import skin
    nombres = skin.listar_skins()
    assert {"default", "bita"} <= set(nombres)
    for n in nombres:
        assert skin.cargar_skin(n, 1.0).animacion("idle").cuadros
