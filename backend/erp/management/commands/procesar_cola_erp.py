from django.core.management.base import BaseCommand

from erp import services
from erp.models import ColaERP


class Command(BaseCommand):
    help = "Envía al ERP los documentos pendientes (respeta la espera entre reintentos)."

    def handle(self, *args, **opciones):
        services.procesar_pendientes()
        for estado in ("PENDIENTE", "ENVIADO", "ERROR"):
            self.stdout.write(f"{estado}: {ColaERP.objects.filter(estado=estado).count()}")
