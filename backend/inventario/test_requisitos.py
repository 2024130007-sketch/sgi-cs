"""Pruebas de los requisitos completados en la versión final."""
from datetime import date, timedelta
from io import BytesIO

from django.core import mail
from django.test import override_settings
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from ajustes import services as ajustes
from almacenes.models import Almacen
from auditoria.models import Bitacora
from compras import services as compras
from erp import services as erp
from erp.models import ColaERP, EquivalenciaAlmacenERP, EquivalenciaERP
from inventario import services as inv
from inventario.models import Existencia, Movimiento, Reserva
from notificaciones.services import enviar_orden_compra
from productos.models import Producto
from proveedores.models import Proveedor
from reposicion.models import Alerta, ReglaReposicion
from reposicion.services import generar_alertas
from transferencias import services as transferencias
from usuarios.models import Usuario


class Base(APITestCase):
    def setUp(self):
        mk = Usuario.objects.create_user
        self.admin = mk("adm", "a@t.pe", "Clave1234!", rol="ADMINISTRADOR")
        self.jefe = mk("jefe", "j@t.pe", "Clave1234!", rol="JEFE_ALMACEN")
        self.operario = mk("op", "o@t.pe", "Clave1234!", rol="OPERARIO")
        self.alm = Almacen.objects.create(nombre="Central", direccion="x")
        self.otro = Almacen.objects.create(nombre="Sur", direccion="y")
        self.prov = Proveedor.objects.create(ruc="20123456789", razon_social="Lácteos SAC", correo="v@l.pe")
        self.prod = Producto.objects.create(sku="L-1", nombre="Leche", categoria="Lácteos", precio=4)
        inv.registrar_ingreso(self.jefe, self.alm, self.prod, 100, "A", date.today() + timedelta(days=200),
                              proveedor=self.prov)
        self.client.force_authenticate(self.jefe)

    def existencia(self, almacen=None):
        return Existencia.objects.get(almacen=almacen or self.alm)

    def orden(self, cantidad=10, aprobar=True):
        o = compras.crear_orden(self.admin, self.prov, self.alm, [{"producto": self.prod, "cantidad": cantidad}])
        if aprobar:
            compras.enviar_a_aprobacion(o)
            compras.aprobar(self.jefe, o)
        return o


class SinConexionTests(Base):
    def _enviar(self, url, clave, cantidad=5):
        return self.client.post(url, {"almacen": self.alm.id, "producto": self.prod.id, "cantidad": cantidad,
                                      "numero_lote": "A", "clave_cliente": clave}, format="json")

    def test_misma_clave_no_duplica_el_ingreso(self):
        a = self._enviar("/api/inventario/ingresos/", "k-1")
        b = self._enviar("/api/inventario/ingresos/", "k-1")
        self.assertEqual((a.status_code, a.data["id"]), (201, b.data["id"]))
        self.assertEqual(self.existencia().cantidad, 105)

    def test_misma_clave_no_duplica_la_salida(self):
        self._enviar("/api/inventario/salidas/", "k-2")
        self._enviar("/api/inventario/salidas/", "k-2")
        self.assertEqual(self.existencia().cantidad, 95)

    def test_claves_distintas_y_sin_clave_registran_cada_una(self):
        for clave in ("k-3", "k-4", None, None):
            self.assertEqual(self._enviar("/api/inventario/ingresos/", clave).status_code, 201)
        self.assertEqual(self.existencia().cantidad, 120)


class ReservaTests(Base):
    def _reservar(self, cantidad=30):
        return self.client.post("/api/inventario/reservas/", {
            "almacen": self.alm.id, "producto": self.prod.id, "cantidad": cantidad}, format="json")

    def test_reservar_aparta_sin_descontar(self):
        self.assertEqual(self._reservar().status_code, 201)
        e = self.existencia()
        self.assertEqual((e.cantidad, e.reservada, e.disponible), (100, 30, 70))
        self.assertEqual(self._reservar(71).status_code, 400)

    def test_confirmar_descuenta_y_cancelar_libera(self):
        uno, dos = self._reservar().data["id"], self._reservar(10).data["id"]
        self.assertEqual(self.client.post(f"/api/inventario/reservas/{uno}/confirmar/").status_code, 200)
        self.assertEqual(self.client.post(f"/api/inventario/reservas/{dos}/cancelar/").status_code, 200)
        e = self.existencia()
        self.assertEqual((e.cantidad, e.reservada), (70, 0))
        self.assertEqual(self.client.post(f"/api/inventario/reservas/{uno}/cancelar/").status_code, 400)
        self.assertEqual(Reserva.objects.filter(estado="PENDIENTE").count(), 0)


class InventarioFinalTests(Base):
    def test_ingreso_vencido_se_rechaza_en_cualquier_producto(self):
        r = self.client.post("/api/inventario/ingresos/", {
            "almacen": self.alm.id, "producto": self.prod.id, "cantidad": 1,
            "fecha_vencimiento": str(date.today() - timedelta(days=1))}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_filtros_de_stock(self):
        def filas(**filtros):
            return len(self.client.get("/api/inventario/stock/", filtros).data)
        self.prod.codigos_barras.create(codigo="7791234567898")
        self.assertEqual(filas(categoria="lácteos") + filas(categoria="Lác"), 1 + filas(categoria="lácteos"))
        self.assertEqual(filas(categoria="Otra"), 0)
        self.assertEqual(filas(lote="A"), 1)
        self.assertEqual(filas(codigo="7791234567898"), 1)
        self.assertEqual(filas(vence_hasta=str(date.today())), 0)
        self.assertEqual(filas(vence_desde=str(date.today())), 1)
        self.assertEqual(self.client.get("/api/inventario/stock/", {"vence_desde": "x"}).status_code, 400)

    def test_trazabilidad_por_codigo_de_barras(self):
        self.prod.codigos_barras.create(codigo="7791234567898")
        r = self.client.get("/api/inventario/lotes/", {"search": "7791234567898"})
        self.assertEqual([l["numero"] for l in r.data], ["A"])

    def test_conflicto_informa_el_stock_actual(self):
        e = self.existencia()
        Existencia.objects.filter(pk=e.pk).update(version=e.version + 1)

        @inv.con_reintentos
        def operacion():
            inv.actualizar_existencia(e, delta_cantidad=-1)

        with self.assertRaises(inv.ConflictoStock) as error:
            operacion()
        self.assertIn("100 disponibles", str(error.exception.detail))

    def test_codigo_simple_con_digito_erroneo_y_datamatrix(self):
        r = self.client.post("/api/productos/escaneo/", {"codigo": "7791234567899"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.prod.codigos_barras.create(codigo="7791234567898")
        r = self.client.post("/api/productos/escaneo/",
                             {"codigo": "]d201077912345678981727123110L9"}, format="json")
        self.assertEqual((r.status_code, r.data["lote"], r.data["vencimiento"]), (200, "L9", "2027-12-31"))


class TransferenciaFinalTests(Base):
    def test_stock_en_transito(self):
        t = transferencias.crear_transferencia(self.jefe, self.alm, self.otro, self.prod, 20)
        transferencias.confirmar_salida(self.jefe, t)
        self.assertEqual(self.existencia(self.otro).en_transito, 20)
        transferencias.confirmar_ingreso(self.jefe, t, {str(t.detalles.get().pk): 18})
        destino = self.existencia(self.otro)
        self.assertEqual((destino.cantidad, destino.en_transito), (18, 0))
        self.assertEqual(t.detalles.get().cantidad_recibida, 18)

    def test_conteo_bloquea_la_confirmacion(self):
        t = transferencias.crear_transferencia(self.jefe, self.alm, self.otro, self.prod, 5)
        ajustes.iniciar_conteo(self.jefe, self.alm, "Conteo")
        r = self.client.post(f"/api/transferencias/{t.pk}/confirmar-salida/")
        self.assertEqual(r.status_code, 400)


class AjusteFinalTests(Base):
    def test_conteo_exige_motivo(self):
        r = self.client.post("/api/ajustes/", {"almacen": self.alm.id}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_baja_por_perdida(self):
        r = self.client.post("/api/bajas/", {"existencia": self.existencia().id, "cantidad": 2,
                                             "tipo": "PERDIDA", "motivo": "No aparece"}, format="json")
        self.assertEqual(r.status_code, 201)

    def test_devolucion_toma_la_orden_de_la_recepcion(self):
        from recepciones.services import registrar_recepcion
        o = self.orden(10)
        registrar_recepcion(self.jefe, o, [{"detalle_orden": o.detalles.get(), "cantidad": 10, "numero_lote": "R"}])
        e = Existencia.objects.get(lote__numero="R")
        baja = ajustes.registrar_baja(self.jefe, e, 1, "DEVOLUCION", "Defectuoso", self.prov)
        self.assertEqual(baja.orden_compra_id, o.pk)


class ComprasFinalTests(Base):
    def test_moneda(self):
        base = {"proveedor": self.prov.id, "almacen_destino": self.alm.id,
                "items": [{"producto": self.prod.id, "cantidad": 1}]}
        self.client.force_authenticate(self.admin)
        r = self.client.post("/api/compras/ordenes/", {**base, "moneda": "USD"}, format="json")
        self.assertEqual((r.status_code, r.data["moneda"]), (201, "USD"))
        r = self.client.post("/api/compras/ordenes/", {**base, "moneda": "EUR"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_correo_con_pdf(self):
        o = self.orden()
        mail.outbox.clear()
        enviar_orden_compra(o)
        nombre, contenido, tipo = mail.outbox[0].attachments[0]
        self.assertEqual((nombre, tipo), (f"orden_compra_{o.pk}.pdf", "application/pdf"))
        self.assertTrue(contenido.startswith(b"%PDF"))

    def test_excedente_solo_con_autorizacion_del_jefe(self):
        o = self.orden(10)
        cuerpo = {"orden_compra": o.pk, "detalles": [
            {"detalle_orden": o.detalles.get().pk, "cantidad": 12, "numero_lote": "E"}]}
        self.assertEqual(self.client.post("/api/recepciones/", cuerpo, format="json").status_code, 400)
        cuerpo["autorizar_exceso"] = True
        self.client.force_authenticate(self.operario)
        self.assertEqual(self.client.post("/api/recepciones/", cuerpo, format="json").status_code, 400)
        self.client.force_authenticate(self.jefe)
        r = self.client.post("/api/recepciones/", cuerpo, format="json")
        self.assertEqual((r.status_code, r.data["estado"]), (201, "COMPLETA"))
        self.assertEqual(o.detalles.get().pendiente, 0)


class AlertasFinalTests(Base):
    def regla(self):
        ReglaReposicion.objects.create(producto=self.prod, almacen=self.alm, stock_seguridad=200,
                                       stock_maximo=300)

    def test_sugerida_descuenta_lo_pendiente_y_avisa_por_correo(self):
        self.orden(50)
        self.regla()
        mail.outbox.clear()
        generar_alertas()
        alerta = Alerta.objects.get(tipo="REPOSICION")
        self.assertEqual(alerta.cantidad_sugerida, 150)  # 300 - (100 + 50)
        self.assertEqual(mail.outbox[0].to, ["j@t.pe"])

    def test_baja_y_transferencia_evaluan_la_reposicion(self):
        ReglaReposicion.objects.create(producto=self.prod, almacen=self.alm, stock_seguridad=95)
        ajustes.registrar_baja(self.jefe, self.existencia(), 10, "DANO", "Roto")
        self.assertEqual(Alerta.objects.filter(tipo="REPOSICION").count(), 1)

    @override_settings(UMBRALES_VENCIMIENTO=(300, 100))
    def test_umbral_de_vencimiento_configurable_sin_duplicar(self):
        self.assertEqual(generar_alertas(), 1)
        self.assertEqual(generar_alertas(), 0)
        self.assertIn("umbral de 300", Alerta.objects.get().mensaje)

    def test_orden_desde_la_alerta(self):
        self.regla()
        generar_alertas()
        alerta = Alerta.objects.get(tipo="REPOSICION")
        self.client.force_authenticate(self.admin)
        r = self.client.post(f"/api/alertas/{alerta.pk}/generar_orden/", {"proveedor": self.prov.pk}, format="json")
        self.assertEqual((r.status_code, r.data["estado"]), (201, "BORRADOR"))
        alerta.refresh_from_db()
        self.assertEqual(alerta.estado, "ATENDIDA")


class ErpFinalTests(Base):
    def test_cada_movimiento_se_encola_con_costo(self):
        ColaERP.objects.all().delete()
        inv.registrar_salida(self.jefe, self.alm, self.prod, 3)
        item = ColaERP.objects.get()
        self.assertEqual((item.tipo, item.payload["lineas"][0]["costo"]), ("SALIDA", "4.00"))

    def test_traduce_almacen_y_reenvia_errores(self):
        item = ColaERP.objects.first()
        item.estado, item.intentos = "ERROR", 5
        item.save()
        EquivalenciaERP.objects.create(producto=self.prod, codigo_erp="P1")
        EquivalenciaAlmacenERP.objects.create(almacen=self.alm, codigo_erp="AL1")
        self.assertEqual(erp.traducir(item.payload)["codigo_erp_almacen"], "AL1")
        r = self.client.post(f"/api/erp/cola/{item.pk}/reenviar/")
        self.assertEqual((r.status_code, r.data["estado"]), (200, "ENVIADO"))
        self.assertEqual(self.client.post(f"/api/erp/cola/{item.pk}/reenviar/").status_code, 400)


class AuditoriaFinalTests(Base):
    def test_guarda_antes_y_despues_con_el_usuario(self):
        o = self.orden(aprobar=False)
        compras.enviar_a_aprobacion(o)
        registro = Bitacora.objects.filter(entidad="OrdenCompra", accion="MODIFICAR").first()
        self.assertEqual((registro.datos_antes["estado"], registro.datos_despues["estado"]), ("BORRADOR", "PENDIENTE"))
        self.assertIsNotNone(registro.usuario)

    def test_no_guarda_contrasenas_y_es_inmutable(self):
        registro = Bitacora.objects.filter(entidad="Usuario").first()
        self.assertNotIn("password", registro.datos_despues)
        with self.assertRaises(PermissionError):
            registro.save()
        with self.assertRaises(PermissionError):
            registro.delete()


class ReportesFinalTests(Base):
    def test_reportes_de_gestion(self):
        inv.registrar_salida(self.jefe, self.alm, self.prod, 10)
        ajustes.registrar_baja(self.jefe, self.existencia(), 2, "DANO", "Roto")
        self.orden()
        for nombre in ("valorizado", "vencimientos", "mermas", "rotacion", "proveedores", "pendientes"):
            pdf = self.client.get(f"/api/reportes/{nombre}/", {"formato": "pdf", "dias": 365})
            self.assertTrue(pdf.content.startswith(b"%PDF"), nombre)
            xlsx = self.client.get(f"/api/reportes/{nombre}/", {"formato": "xlsx", "dias": 365})
            filas = list(load_workbook(BytesIO(xlsx.content)).active.values)
            self.assertGreater(len(filas), 1, nombre)
        r = self.client.get("/api/reportes/kardex/", {"formato": "xlsx", "producto": self.prod.pk})
        self.assertEqual(r.status_code, 200)
