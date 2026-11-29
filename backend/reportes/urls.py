from django.urls import path, re_path
from .views import ReporteGestionView
from .views import ReporteKardexView, ReporteOrdenesView, ReporteStockView

urlpatterns = [
    path("reportes/stock/", ReporteStockView.as_view(), name="reporte-stock"),
    path("reportes/kardex/", ReporteKardexView.as_view(), name="reporte-kardex"),
    path("reportes/ordenes/", ReporteOrdenesView.as_view(), name="reporte-ordenes"),
    re_path(r"^reportes/(?P<nombre>valorizado|vencimientos|mermas|rotacion|proveedores|pendientes)/$",
            ReporteGestionView.as_view()),
]
