from .views import EquivalenciaAlmacenViewSet, EquivalenciaProveedorViewSet
from rest_framework.routers import DefaultRouter
from .views import ColaViewSet, EquivalenciaViewSet

router = DefaultRouter()
router.register("erp/cola", ColaViewSet, basename="erp-cola")
router.register("erp/equivalencias", EquivalenciaViewSet, basename="erp-equivalencia")
router.register("erp/equivalencias-almacen", EquivalenciaAlmacenViewSet, basename="erp-eq-almacen")
router.register("erp/equivalencias-proveedor", EquivalenciaProveedorViewSet, basename="erp-eq-proveedor")
urlpatterns = router.urls