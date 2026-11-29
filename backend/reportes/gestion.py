"""Datos de los reportes de gestión (RF-53). Cada función devuelve (título, columnas, filas)."""
from datetime import date, timedelta

from django.db.models import Sum
from django.utils import timezone

from ajustes.models import Baja
from compras.models import DetalleOrdenCompra, OrdenCompra
from inventario.models import DetalleMovimiento, Existencia
from productos.models import Producto
from proveedores.models import Proveedor


def _dias(parametros, defecto):
    try:
        return max(int(parametros.get("dias", defecto)), 1)
    except ValueError:
        return defecto


def valorizado(parametros):
    filas, total = [], 0
    for p in Producto.objects.order_by("sku"):
        unidades = Existencia.objects.filter(lote__producto=p).aggregate(t=Sum("cantidad"))["t"] or 0
        if unidades:
            valor = unidades * p.precio
            total += valor
            filas.append((p.sku, p.nombre, unidades, p.precio, valor))
    filas.append(("", "TOTAL", "", "", total))
    return "Stock valorizado", ["SKU", "Producto", "Unidades", "Precio", "Valor"], filas


def vencimientos(parametros):
    limite = date.today() + timedelta(days=_dias(parametros, 90))
    qs = Existencia.objects.select_related("lote__producto", "almacen").filter(
        cantidad__gt=0, lote__fecha_vencimiento__lte=limite).order_by("lote__fecha_vencimiento")
    filas = [(e.lote.producto.sku, e.lote.producto.nombre, e.lote.numero, e.almacen.nombre,
              e.lote.fecha_vencimiento, (e.lote.fecha_vencimiento - date.today()).days, e.cantidad) for e in qs]
    return "Productos próximos a vencer", ["SKU", "Producto", "Lote", "Almacén", "Vence", "Días", "Cantidad"], filas


def mermas(parametros):
    qs = Baja.objects.select_related("lote__producto", "almacen").exclude(tipo=Baja.Tipo.DEVOLUCION)
    filas = [(timezone.localtime(b.fecha).strftime("%Y-%m-%d"), b.get_tipo_display(), b.lote.producto.sku,
              b.lote.numero, b.almacen.nombre, b.cantidad, b.cantidad * b.lote.producto.precio, b.motivo) for b in qs]
    return "Mermas", ["Fecha", "Tipo", "SKU", "Lote", "Almacén", "Cantidad", "Valor", "Motivo"], filas


def rotacion(parametros):
    dias = _dias(parametros, 30)
    desde = timezone.now() - timedelta(days=dias)
    filas = []
    for p in Producto.objects.order_by("sku"):
        salidas = DetalleMovimiento.objects.filter(
            lote__producto=p, movimiento__tipo="SALIDA", movimiento__fecha__gte=desde
        ).aggregate(t=Sum("cantidad"))["t"] or 0
        stock = Existencia.objects.filter(lote__producto=p).aggregate(t=Sum("cantidad"))["t"] or 0
        if salidas or stock:
            indice = round(salidas / stock, 2) if stock else "-"
            filas.append((p.sku, p.nombre, salidas, stock, indice))
    return (f"Rotación de inventario ({dias} días)",
            ["SKU", "Producto", "Salidas", "Stock actual", "Salidas / stock"], filas)


def proveedores(parametros):
    filas = []
    for p in Proveedor.objects.order_by("razon_social"):
        lineas = DetalleOrdenCompra.objects.filter(orden__proveedor=p).exclude(
            orden__estado__in=["BORRADOR", "PENDIENTE", "RECHAZADA", "CANCELADA"])
        pedidas = sum(d.cantidad for d in lineas)
        recibidas = sum(min(d.cantidad_recibida, d.cantidad) for d in lineas)
        cumplimiento = f"{round(100 * recibidas / pedidas, 1)} %" if pedidas else "-"
        filas.append((p.ruc, p.razon_social, pedidas, recibidas, cumplimiento))
    return "Cumplimiento de proveedores", ["RUC", "Proveedor", "Pedidas", "Recibidas", "Cumplimiento"], filas


def pendientes(parametros):
    qs = OrdenCompra.objects.select_related("proveedor", "almacen_destino").filter(
        estado__in=["PENDIENTE", "APROBADA", "ENVIADA", "RECIBIDA_PARCIAL"])
    filas = [(f"OC-{o.pk}", o.proveedor.razon_social, o.almacen_destino.nombre, o.get_estado_display(),
              sum(d.pendiente for d in o.detalles.all()), o.moneda, o.total) for o in qs]
    return ("Órdenes de compra pendientes",
            ["Orden", "Proveedor", "Almacén", "Estado", "Por recibir", "Moneda", "Total"], filas)


REPORTES = {"valorizado": valorizado, "vencimientos": vencimientos, "mermas": mermas,
            "rotacion": rotacion, "proveedores": proveedores, "pendientes": pendientes}
