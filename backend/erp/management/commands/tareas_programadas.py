"""Planificador: alertas, envío al ERP y respaldo. Se puede dejar corriendo o programar en el sistema."""
import time

from django.core.management import call_command
from django.core.management.base import BaseCommand

from erp.services import procesar_pendientes
from reposicion.services import generar_alertas


class Command(BaseCommand):
    help = "Ejecuta las tareas automáticas. Con --cada N repite cada N segundos."

    def add_arguments(self, parser):
        parser.add_argument("--cada", type=int, default=0, help="segundos entre ciclos (0 = una sola vez)")
        parser.add_argument("--respaldo-cada", type=int, default=3600, help="segundos entre respaldos")

    def handle(self, *args, **opciones):
        ultimo_respaldo = 0.0
        while True:
            self.stdout.write(f"Alertas nuevas: {generar_alertas()}")
            procesar_pendientes()
            self.stdout.write("Cola del ERP procesada.")
            if time.monotonic() - ultimo_respaldo >= opciones["respaldo_cada"] or not ultimo_respaldo:
                call_command("respaldar_bd")
                ultimo_respaldo = time.monotonic()
            if not opciones["cada"]:
                return
            time.sleep(opciones["cada"])
