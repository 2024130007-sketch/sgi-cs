"""Servicios de envío de correos del SGI-CS."""

from django.core.mail import EmailMessage
from reportes.services import pdf
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from compras.models import OrdenCompra


def enviar_orden_compra(orden):
    """Envía una orden aprobada al correo de su proveedor."""

    if orden.estado != OrdenCompra.Estado.APROBADA:
        raise ValidationError(
            "Solo se pueden enviar órdenes de compra aprobadas."
        )

    proveedor = orden.proveedor

    if not proveedor.correo:
        raise ValidationError(
            "El proveedor no tiene un correo electrónico registrado."
        )

    lineas = [
        "Estimado proveedor:",
        "",
        "Adjuntamos los datos de la orden de compra.",
        f"Orden: {orden.id}",
        f"Proveedor: {proveedor.razon_social}",
        f"Almacén de destino: {orden.almacen_destino.nombre}",
        "",
        "Detalle de productos:",
    ]

    simbolo = "S/" if orden.moneda == "PEN" else "US$"
    filas = []
    for detalle in orden.detalles.select_related("producto").all():
        filas.append((detalle.producto.sku, detalle.producto.nombre, detalle.cantidad,
                      f"{simbolo} {detalle.precio_unitario}", f"{simbolo} {detalle.subtotal}"))
        lineas.append(
            f"- {detalle.producto.nombre} "
            f"(SKU: {detalle.producto.sku}) | "
            f"Cantidad: {detalle.cantidad} | "
            f"Precio unitario: {simbolo} {detalle.precio_unitario} | "
            f"Subtotal: {simbolo} {detalle.subtotal}"
        )

    lineas.extend([
        "",
        f"Total de la orden: {simbolo} {orden.total}",
        "",
        "Atentamente,",
        "Sistema de Gestión de Inventarios y Cadena de Suministro",
    ])

    correo = EmailMessage(
        subject=f"SGI-CS - Orden de compra N.° {orden.id}",
        body="\n".join(lineas),
        to=[proveedor.correo],
    )
    filas.append(("", "TOTAL", "", "", f"{simbolo} {orden.total}"))
    titulo = f"Orden de compra N.° {orden.id} - {proveedor.razon_social}"
    adjunto = pdf(titulo, ["SKU", "Producto", "Cantidad", "Precio unit.", "Subtotal"], filas)
    correo.attach(f"orden_compra_{orden.id}.pdf", adjunto, "application/pdf")  # RF-37
    enviados = correo.send(fail_silently=False)

    if enviados != 1:
        raise ValidationError(
            "No se pudo confirmar el envío del correo."
        )

    orden.estado = OrdenCompra.Estado.ENVIADA
    orden.fecha_envio = timezone.now()
    orden.save(update_fields=["estado", "fecha_envio"])

    return orden
