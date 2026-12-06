"""Ejecutar cosas en segundo plano sin congelar la interfaz.

    en_segundo_plano(funcion, args..., al_terminar=cb, al_fallar=cb_error)
        corre 'funcion' en un hilo aparte; los callbacks se llaman en el hilo de la interfaz.

    en_hilo_principal(funcion)
        desde un hilo secundario, ejecuta 'funcion' en el hilo de la interfaz y devuelve su resultado
        (para tocar ventanas o datos de Qt desde el chat con IA, por ejemplo).
"""
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Qt, Signal

_pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="asistente")
_puente = None


class _Puente(QObject):
    entregar = Signal(object, object, object, object)   # al_terminar, al_fallar, resultado, error
    invocar = Signal(object)

    def __init__(self):
        super().__init__()
        self.entregar.connect(self._entregar, Qt.QueuedConnection)
        self.invocar.connect(lambda f: f(), Qt.QueuedConnection)

    @staticmethod
    def _entregar(al_terminar, al_fallar, resultado, error):
        if error is not None:
            if al_fallar:
                al_fallar(error)
            else:
                traceback.print_exception(type(error), error, error.__traceback__)
        elif al_terminar:
            al_terminar(resultado)


def iniciar():
    """Se llama una vez desde el hilo principal, después de crear la QApplication."""
    global _puente
    if _puente is None:
        _puente = _Puente()


def en_segundo_plano(funcion, *args, al_terminar=None, al_fallar=None, **kwargs):
    iniciar()

    def trabajo():
        try:
            resultado = funcion(*args, **kwargs)
        except Exception as e:  # noqa: BLE001 - se entrega al callback de error
            _puente.entregar.emit(None, al_fallar, None, e)
            return
        _puente.entregar.emit(al_terminar, None, resultado, None)

    return _pool.submit(trabajo)


def en_hilo_principal(funcion, timeout: float = 30):
    if threading.current_thread() is threading.main_thread():
        return funcion()
    caja: dict = {}
    listo = threading.Event()

    def envoltorio():
        try:
            caja["r"] = funcion()
        except Exception as e:  # noqa: BLE001
            caja["e"] = e
        finally:
            listo.set()

    _puente.invocar.emit(envoltorio)
    if not listo.wait(timeout):
        raise TimeoutError("La interfaz no respondió a tiempo")
    if "e" in caja:
        raise caja["e"]
    return caja.get("r")
