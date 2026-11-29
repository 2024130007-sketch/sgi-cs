"""Recuerda la petición en curso para saber qué usuario hizo cada cambio."""
from contextvars import ContextVar

_peticion = ContextVar("peticion", default=None)


class MiddlewarePeticion:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        marca = _peticion.set(request)
        try:
            return self.get_response(request)
        finally:
            _peticion.reset(marca)


def usuario_actual():
    # DRF copia el usuario autenticado por JWT en la petición de Django
    usuario = getattr(_peticion.get(), "user", None)
    return usuario if usuario is not None and usuario.is_authenticated else None
