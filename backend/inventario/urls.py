from .views import ReservaAccionView, ReservaListaView
from django.urls import path, re_path

from .views import (IngresoView, LoteEstadoView, LoteListView, LoteTrazabilidadView,
                    MovimientoListView, SalidaView, StockView)

urlpatterns = [
    path("inventario/ingresos/", IngresoView.as_view()),
    path("inventario/salidas/", SalidaView.as_view()),
    path("inventario/reservas/", ReservaListaView.as_view()),
    re_path(r"^inventario/reservas/(?P<pk>\d+)/(?P<accion>confirmar|cancelar)/$", ReservaAccionView.as_view()),
    path("inventario/stock/", StockView.as_view()),
    path("inventario/movimientos/", MovimientoListView.as_view()),
    path("inventario/lotes/", LoteListView.as_view()),
    path("inventario/lotes/<int:pk>/trazabilidad/", LoteTrazabilidadView.as_view()),
    path("inventario/lotes/<int:pk>/estado/", LoteEstadoView.as_view()),
]
