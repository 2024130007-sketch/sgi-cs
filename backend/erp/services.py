from rest_framework.exceptions import ValidationError
from .models import EquivalenciaAlmacenERP, EquivalenciaProveedorERP
from datetime import timedelta
from django.utils import timezone
from django.conf import settings
from .models import ColaERP, EquivalenciaERP

MAX_INTENTOS = 5

class ErrorERP(Exception):
    pass

def encolar(tipo, payload):
    """Agrega un evento a la cola para ser enviado al ERP."""
    return ColaERP.objects.create(tipo=tipo, payload=payload)

def traducir(payload):
    """#30: Traduce los SKUs del sistema a los códigos del ERP."""
    lineas = []
    for l in payload.get("lineas", []):
        eq = EquivalenciaERP.objects.filter(producto__sku=l["sku"]).first()
        if not eq:
            raise ErrorERP(f"Sin equivalencia ERP para el SKU {l['sku']}")
        lineas.append({**l, "codigo_erp": eq.codigo_erp, "unidad": eq.unidad_erp})
    datos = {**payload, "lineas": lineas}
    for modelo, campo in ((EquivalenciaAlmacenERP, "almacen"), (EquivalenciaProveedorERP, "proveedor")):
        eq = modelo.objects.filter(**{f"{campo}_id": payload.get(f"{campo}_id") or 0}).first()
        if eq:
            datos[f"codigo_erp_{campo}"] = eq.codigo_erp
    return datos

def enviar_al_erp(datos):
    """Cliente ERP simulado. Se puede tumbar para probar los reintentos."""
    if getattr(settings, "ERP_SIMULAR_CAIDA", False):
        raise ErrorERP("ERP no disponible (simulado)")
    return {"ok": True}

def procesar_pendientes():
    """Toma los pendientes y los envía. Reintenta con espera creciente."""
    ahora = timezone.now()
    # Tomamos los pendientes cuyo tiempo de reintento ya pasó
    pendientes = ColaERP.objects.filter(estado="PENDIENTE", proximo_intento__lte=ahora)
    
    for item in pendientes:
        try:
            enviar_al_erp(traducir(item.payload))
            item.estado = "ENVIADO"
        except ErrorERP as e:
            item.intentos += 1
            item.ultimo_error = str(e)[:300]
            if item.intentos >= MAX_INTENTOS:
                item.estado = "ERROR"
            else:
                # Espera 2, 4, 8... minutos
                item.proximo_intento = ahora + timedelta(minutes=2 ** item.intentos)
        item.save()


def encolar_movimiento(mov):
    """RF-48: un documento por cada movimiento de inventario, con producto, cantidad, costo, almacén y fecha."""
    lineas = [{"sku": d.lote.producto.sku, "cantidad": d.cantidad, "lote": d.lote.numero,
               "costo": str(d.lote.producto.precio)}
              for d in mov.detalles.select_related("lote__producto")]
    return encolar(mov.tipo, {"movimiento_id": mov.pk, "almacen_id": mov.almacen_id,
                              "almacen": mov.almacen.nombre, "fecha": mov.fecha.isoformat(),
                              "documento": mov.documento_origen, "lineas": lineas})


def reenviar(item):
    """RF-51: vuelve a intentar un documento que quedó en Error."""
    if item.estado != "ERROR":
        raise ValidationError("Solo se reenvían los documentos con error.")
    item.estado, item.intentos, item.ultimo_error = "PENDIENTE", 0, ""
    item.proximo_intento = timezone.now()
    item.save()
    procesar_pendientes()
    item.refresh_from_db()
    return item
