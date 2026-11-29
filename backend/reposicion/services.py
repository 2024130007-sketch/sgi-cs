"""Servicio de alertas (ServicioAlertas del Hito 1)."""
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from rest_framework.exceptions import ValidationError
from compras.models import DetalleOrdenCompra
from compras.services import crear_orden
from usuarios.models import Usuario

from datetime import date, timedelta
from django.db.models import Sum
from inventario.models import Existencia
from .models import Alerta, ReglaReposicion

UMBRALES_VENCIMIENTO = (90, 60, 30)  # RF-43

def stock_disponible(producto, almacen):
    agg = Existencia.objects.filter(lote__producto=producto, almacen=almacen).aggregate(
        c=Sum("cantidad"), r=Sum("reservada"))
    return (agg["c"] or 0) - (agg["r"] or 0)

def pendiente_por_recibir(producto, almacen):
    """Unidades pedidas en órdenes abiertas que todavía no llegan."""
    detalles = DetalleOrdenCompra.objects.filter(
        producto=producto, orden__almacen_destino=almacen,
        orden__estado__in=["PENDIENTE", "APROBADA", "ENVIADA", "RECIBIDA_PARCIAL"])
    return sum(d.pendiente for d in detalles)


def notificar(alerta):
    """RF-44: la alerta aparece en el panel y se envía por correo al Jefe y al Comprador."""
    correos = list(Usuario.objects.filter(is_active=True, rol__in=["JEFE_ALMACEN", "COMPRADOR"])
                   .exclude(email="").values_list("email", flat=True))
    if correos:
        send_mail(f"SGI-CS - Alerta de {alerta.get_tipo_display().lower()}: {alerta.producto.nombre}",
                  alerta.mensaje, None, correos, fail_silently=True)


def evaluar_reposicion(producto, almacen):
    """RF-41, RF-42, RF-45: alerta si disponible <= punto de reorden y no hay otra abierta."""
    regla = ReglaReposicion.objects.filter(producto=producto, almacen=almacen).first()
    if not regla:
        return None
    disp = stock_disponible(producto, almacen)
    if disp > regla.punto_reorden:
        return None
    if Alerta.objects.filter(tipo="REPOSICION", producto=producto, almacen=almacen,
                             estado="ABIERTA").exists():
        return None
    sugerida = max(regla.stock_maximo - (disp + pendiente_por_recibir(producto, almacen)), 0)
    alerta = Alerta.objects.create(
        tipo="REPOSICION", producto=producto, almacen=almacen, cantidad_sugerida=sugerida,
        mensaje=f"Stock {disp} <= punto de reorden {regla.punto_reorden} en {almacen.nombre}."
    )
    notificar(alerta)
    return alerta


def generar_alertas():
    """Verificación periódica (CU-14). Devuelve cuántas alertas nuevas se crearon."""
    nuevas = 0
    for regla in ReglaReposicion.objects.select_related("producto", "almacen"):
        if evaluar_reposicion(regla.producto, regla.almacen):
            nuevas += 1
    hoy = date.today()
    umbrales = sorted(getattr(settings, "UMBRALES_VENCIMIENTO", UMBRALES_VENCIMIENTO))  # RF-43
    limite = hoy + timedelta(days=umbrales[-1])
    for e in Existencia.objects.select_related("lote__producto", "almacen").filter(
            cantidad__gt=0, lote__fecha_vencimiento__isnull=False, lote__fecha_vencimiento__lte=limite):
        dias = (e.lote.fecha_vencimiento - hoy).days
        if dias < 0:
            mensaje = f"Lote {e.lote.numero} VENCIDO hace {-dias} día(s)."
        else:
            umbral = next(u for u in umbrales if dias <= u)
            mensaje = f"Lote {e.lote.numero} vence en {dias} día(s) (umbral de {umbral} días)."
        abierta = Alerta.objects.filter(tipo="VENCIMIENTO", lote=e.lote, almacen=e.almacen,
                                        estado="ABIERTA").first()
        if abierta:  # RF-45: no se duplica; solo se actualiza el aviso
            if abierta.mensaje != mensaje:
                abierta.mensaje = mensaje
                abierta.save(update_fields=["mensaje"])
            continue
        notificar(Alerta.objects.create(tipo="VENCIMIENTO", producto=e.lote.producto, almacen=e.almacen,
                                        lote=e.lote, mensaje=mensaje))
        nuevas += 1
    return nuevas


@transaction.atomic
def generar_orden(usuario, alerta, proveedor, precio_unitario=0, cantidad=None):
    """RF-46: crea una orden de compra en borrador desde una alerta de reposición."""
    if alerta.tipo != "REPOSICION" or alerta.estado != "ABIERTA":
        raise ValidationError("Solo una alerta de reposición abierta genera una orden.")
    cantidad = cantidad or alerta.cantidad_sugerida
    if int(cantidad) <= 0:
        raise ValidationError("No hay cantidad sugerida: ya hay suficiente pedido en curso.")
    orden = crear_orden(usuario, proveedor, alerta.almacen,
                        [{"producto": alerta.producto, "cantidad": cantidad, "precio_unitario": precio_unitario}],
                        f"Sugerida por la alerta {alerta.pk}")
    alerta.estado, alerta.motivo = "ATENDIDA", f"Se generó la orden OC-{orden.pk} en borrador."
    alerta.save(update_fields=["estado", "motivo"])
    return orden
