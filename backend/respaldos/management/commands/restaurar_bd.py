"""Restaura la base de datos desde un respaldo. Detenga el servidor antes de usarlo."""
import shutil
import sqlite3
import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connections


class Command(BaseCommand):
    help = "Restaura db.sqlite3 desde un archivo de respaldos_bd (guarda antes una copia de la actual)."

    def add_arguments(self, parser):
        parser.add_argument("archivo")

    def handle(self, *args, **opciones):
        inicio = time.perf_counter()
        origen = Path(opciones["archivo"])
        if not origen.is_file():
            origen = Path(settings.BASE_DIR) / opciones["archivo"]
        if not origen.is_file():
            raise CommandError("No existe el archivo de respaldo indicado.")
        conexion = sqlite3.connect(origen)
        try:
            if conexion.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise CommandError("El respaldo está dañado.")
        except sqlite3.DatabaseError as error:
            raise CommandError(f"El archivo no es una base de datos válida: {error}") from error
        finally:
            conexion.close()
        destino = Path(settings.DATABASES["default"]["NAME"])
        connections.close_all()
        if destino.exists():
            shutil.copy2(destino, destino.with_suffix(".antes_de_restaurar.sqlite3"))
        shutil.copy2(origen, destino)
        self.stdout.write(self.style.SUCCESS(
            f"Base de datos restaurada en {time.perf_counter() - inicio:.2f} s."))
