"""Punto de entrada del Asistente Virtual.

Ejecutar:  python main.py   (o iniciar.bat)
"""
import os
import sys
import traceback
from datetime import datetime

from app.rutas import carpeta_datos

ID_INSTANCIA = "AsistenteVirtual-instancia-unica"


def esconder_consola():
    """Con algunos Python nuevos (el instalador de python.org de 3.13/3.14), el pythonw.exe del
    entorno virtual abre igual una ventana negra, y si la cerrás se cierra el asistente.
    Si arrancamos con pythonw y aun así hay una consola pegada, la escondemos.
    (Si lo arrancás a propósito con python.exe desde una terminal, no se toca.)"""
    if sys.platform != "win32" or "--consola" in sys.argv:
        return
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        ventana = k32.GetConsoleWindow()
        if not ventana:
            return
        titulo = ctypes.create_unicode_buffer(512)
        k32.GetConsoleTitleW(titulo, 512)
        con_w = (os.path.basename(sys.executable).lower().startswith("pythonw")
                 or "pythonw" in titulo.value.lower())
        if not con_w:
            return
        ctypes.windll.user32.ShowWindow(ventana, 0)  # SW_HIDE
        k32.FreeConsole()
        # Windows deja apuntando a la consola que ya no existe; si no se limpian,
        # cualquier programa que lancemos (pip, powershell...) falla con "WinError 50".
        for std in (-10, -11, -12):  # entrada, salida, errores
            k32.SetStdHandle(std, None)
        # sin consola, escribir en pantalla daría error: lo mandamos a la nada
        nulo = open(os.devnull, "w", encoding="utf-8")
        sys.stdout = sys.stderr = nulo
    except Exception:
        pass


esconder_consola()


def registrar_error(tipo, valor, tb):
    """Guarda el error en error.log y lo muestra en un cartel (con pythonw no hay consola)."""
    detalle = "".join(traceback.format_exception(tipo, valor, tb))
    ruta_log = carpeta_datos() / "error.log"
    try:
        with open(ruta_log, "a", encoding="utf-8") as f:
            f.write(f"\n===== {datetime.now():%Y-%m-%d %H:%M:%S} =====\n{detalle}")
    except OSError:
        pass
    # si el asistente ya está en pantalla, que lo cuente él (animación de error grave)
    try:
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        asistente = getattr(app, "asistente", None) if app else None
        if asistente is not None:
            asistente.error_grave(f"¡Algo se rompió adentro mío! 💥\n{valor}\n\n"
                                  f"Guardé el detalle en error.log. Haceme clic para reiniciarme.")
            return
    except Exception:
        pass  # si falla mostrando el error, caemos al cartel de Windows
    mensaje = (f"El asistente tuvo un error:\n\n{valor}\n\n"
               f"El detalle quedó guardado en:\n{ruta_log}")
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, mensaje, "Asistente Virtual - Error", 0x10)
    else:
        print(detalle, file=sys.__stderr__)


sys.excepthook = registrar_error


def ya_esta_abierto() -> bool:
    """Evita abrir dos asistentes a la vez."""
    from PySide6.QtNetwork import QLocalSocket
    sock = QLocalSocket()
    sock.connectToServer(ID_INSTANCIA)
    abierto = sock.waitForConnected(300)
    sock.abort()
    return abierto


def main():
    from PySide6.QtCore import Qt
    from PySide6.QtNetwork import QLocalServer
    from PySide6.QtWidgets import QApplication

    from app.asistente import Asistente

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("Asistente Virtual")
    app.setQuitOnLastWindowClosed(False)   # vive en la bandeja aunque no haya ventanas
    from PySide6.QtCore import QLocale
    QLocale.setDefault(QLocale(QLocale.Spanish, QLocale.Argentina))   # calendario y fechas en castellano
    from app import temas
    temas.aplicar(temas.TEMAS[temas.TEMA_POR_DEFECTO])   # el asistente después aplica el tema elegido

    if ya_esta_abierto():
        print("El asistente ya está abierto.")
        return 0

    servidor = QLocalServer()
    QLocalServer.removeServer(ID_INSTANCIA)
    servidor.listen(ID_INSTANCIA)

    app.asistente = Asistente(app)  # se guarda en la app para mantener la referencia viva
    return app.exec()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except BaseException:
        registrar_error(*sys.exc_info())
        sys.exit(1)
