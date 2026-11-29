from django.db import transaction 
from rest_framework.exceptions import ValidationError 
 
from inventario.models import DetalleMovimiento, Existencia, Movimiento 
from inventario.services import actualizar_existencia, con_reintentos, existencias_fefo 
from erp.services import encolar_movimiento
from reposicion.services import evaluar_reposicion
from .models import DetalleTransferencia, Transferencia 
 
E = Transferencia.Estado 
 
 
def _sin_conteo(*almacenes):
    for almacen in almacenes:
        almacen.refresh_from_db()
        if almacen.en_conteo:
            raise ValidationError("Un almacén está en conteo físico; no admite movimientos.")  # RF-24


@con_reintentos
@transaction.atomic
def crear_transferencia(usuario, origen, destino, producto, cantidad):
    """Reserva el stock del origen por FEFO (RF-18, RF-19)."""
    if origen == destino:
        raise ValidationError("El almacén de origen y destino deben ser distintos.")
    _sin_conteo(origen, destino)
    if int(cantidad) <= 0:
        raise ValidationError("La cantidad debe ser mayor a cero.")
    cantidad = int(cantidad)
    existencias = existencias_fefo(producto, origen)
    disponible = sum(e.disponible for e in existencias)
    if cantidad > disponible:
        raise ValidationError(f"Stock insuficiente: hay {disponible} disponibles en {origen.nombre}.")
    t = Transferencia.objects.create(origen=origen, destino=destino, creada_por=usuario)
    restante = cantidad
    for e in existencias:
        tomar = min(e.disponible, restante)
        if tomar <= 0:
            continue
        actualizar_existencia(e, delta_reservada=tomar)
        DetalleTransferencia.objects.create(transferencia=t, lote=e.lote, cantidad=tomar)
        restante -= tomar
        if restante == 0:
            break
    return t


@con_reintentos
@transaction.atomic
def confirmar_salida(usuario, t):
    t = Transferencia.objects.select_for_update().get(pk=t.pk)
    if t.estado != E.PENDIENTE:
        raise ValidationError("Solo una transferencia pendiente puede confirmar su salida.")
    _sin_conteo(t.origen)
    mov = Movimiento.objects.create(tipo=Movimiento.Tipo.TRANSFERENCIA_SALIDA, almacen=t.origen,
                                    usuario=usuario, documento_origen=f"TRF-{t.pk}")
    productos = set()
    for d in t.detalles.select_related("lote__producto"):
        e = Existencia.objects.select_for_update().get(lote=d.lote, almacen=t.origen)
        actualizar_existencia(e, delta_cantidad=-d.cantidad, delta_reservada=-d.cantidad)
        destino, _ = Existencia.objects.select_for_update().get_or_create(lote=d.lote, almacen=t.destino)
        actualizar_existencia(destino, delta_en_transito=d.cantidad)  # RF-27
        DetalleMovimiento.objects.create(movimiento=mov, lote=d.lote, cantidad=d.cantidad)
        productos.add(d.lote.producto)
    t.estado = E.EN_TRANSITO
    t.save(update_fields=["estado"])
    for producto in productos:
        evaluar_reposicion(producto, t.origen)  # RF-41
    encolar_movimiento(mov)
    return t


@con_reintentos
@transaction.atomic
def confirmar_ingreso(usuario, t, recibidas=None):
    """`recibidas`: {detalle_id: cantidad}. Si no se indica, se asume todo lo enviado."""
    t = Transferencia.objects.select_for_update().get(pk=t.pk)
    if t.estado != E.EN_TRANSITO:
        raise ValidationError("Solo una transferencia en tránsito puede confirmar su ingreso.")
    _sin_conteo(t.destino)
    recibidas = recibidas or {}
    mov = Movimiento.objects.create(tipo=Movimiento.Tipo.TRANSFERENCIA_INGRESO, almacen=t.destino,
                                    usuario=usuario, documento_origen=f"TRF-{t.pk}")
    for d in t.detalles.all():
        valor = recibidas.get(str(d.pk), recibidas.get(d.pk, d.cantidad))
        try:
            cant = int(valor)
        except (TypeError, ValueError):
            raise ValidationError("La cantidad recibida debe ser un número.")
        if cant < 0 or cant > d.cantidad:
            raise ValidationError("La cantidad recibida no puede ser negativa ni mayor a la enviada.")
        d.cantidad_recibida = cant
        d.save(update_fields=["cantidad_recibida"])
        e, _ = Existencia.objects.select_for_update().get_or_create(lote=d.lote, almacen=t.destino)
        actualizar_existencia(e, delta_cantidad=cant, delta_en_transito=-min(d.cantidad, e.en_transito))
        DetalleMovimiento.objects.create(movimiento=mov, lote=d.lote, cantidad=cant)
    t.estado = E.COMPLETADA
    t.save(update_fields=["estado"])
    encolar_movimiento(mov)
    return t


@con_reintentos
@transaction.atomic
def cancelar(t):
    t = Transferencia.objects.select_for_update().get(pk=t.pk)
    if t.estado != E.PENDIENTE:
        raise ValidationError("Solo se puede cancelar una transferencia pendiente.")
    for d in t.detalles.all():  # libera la reserva (RF-18)
        e = Existencia.objects.select_for_update().get(lote=d.lote, almacen=t.origen)
        actualizar_existencia(e, delta_reservada=-d.cantidad)
    t.estado = E.CANCELADA
    t.save(update_fields=["estado"])
    return t
