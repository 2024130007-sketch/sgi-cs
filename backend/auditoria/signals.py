"""Bitácora automática (RF-06): quién cambió qué, con los datos de antes y después."""
from django.db.models.signals import post_delete, post_save, pre_save

from almacenes.models import Almacen
from ajustes.models import Ajuste, Baja
from compras.models import DetalleOrdenCompra, OrdenCompra
from inventario.models import Existencia, Lote, Movimiento
from productos.models import CodigoBarras, Producto
from proveedores.models import Proveedor
from recepciones.models import Recepcion
from reposicion.models import ReglaReposicion
from transferencias.models import Transferencia
from usuarios.models import Usuario
from .contexto import usuario_actual
from .models import Bitacora

AUDITADOS = (Usuario, Producto, CodigoBarras, Almacen, Proveedor, Lote, Existencia, Movimiento,
             Transferencia, Ajuste, Baja, OrdenCompra, DetalleOrdenCompra, Recepcion, ReglaReposicion)
SECRETOS = {"password", "last_login"}


def datos(instancia):
    salida = {}
    for campo in instancia._meta.concrete_fields:
        if campo.name in SECRETOS:
            continue
        valor = getattr(instancia, campo.attname)
        salida[campo.name] = valor if isinstance(valor, (int, bool, type(None))) else str(valor)
    return salida


def registrar_cambio(instancia, accion, antes=None, despues=None):
    usuario = usuario_actual() or getattr(instancia, "usuario", None) or getattr(instancia, "creada_por", None)
    if antes and despues:
        cambios = [f"{k}: {antes.get(k)} → {v}" for k, v in despues.items() if antes.get(k) != v]
        resumen = "; ".join(cambios) or "Sin cambios"
    else:
        resumen = "; ".join(f"{k}: {v}" for k, v in (despues or antes or {}).items() if k != "id")
    Bitacora.objects.create(
        usuario=usuario, accion=accion, entidad=instancia.__class__.__name__, entidad_id=instancia.pk,
        detalle=resumen[:250], datos_antes=antes, datos_despues=despues)


def antes_de_guardar(sender, instance, raw=False, **kwargs):
    previo = sender.objects.filter(pk=instance.pk).first() if instance.pk and not raw else None
    instance._datos_antes = datos(previo) if previo else None


def al_guardar(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    antes, despues = getattr(instance, "_datos_antes", None), datos(instance)
    if not created and antes == despues:
        return
    accion = Bitacora.Accion.CREAR if created else Bitacora.Accion.MODIFICAR
    registrar_cambio(instance, accion, antes, despues)


def al_eliminar(sender, instance, **kwargs):
    registrar_cambio(instance, Bitacora.Accion.ELIMINAR, datos(instance))


for modelo in AUDITADOS:
    pre_save.connect(antes_de_guardar, sender=modelo)
    post_save.connect(al_guardar, sender=modelo)
    post_delete.connect(al_eliminar, sender=modelo)
