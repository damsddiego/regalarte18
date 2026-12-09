# -*- coding: utf-8 -*-
import uuid

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestCycleApp(TransactionCase):
    """Captura de conteos cíclicos desde la app de inventario móvil. Las
    tabletas comparten el usuario ``bodega``; lo que identifica quién contó es
    la tableta."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warehouse = cls.env["stock.warehouse"].create({"name": "Cíclicos app", "code": "CAPP"})
        cls.stock = cls.warehouse.lot_stock_id
        cls.config = cls.env["sng.cycle.count.config"].create({
            "name": "Cíclicos app", "location_ids": [Command.set(cls.stock.ids)],
            "min_days_between_counts": 0,
        })
        cls.supervisor = new_test_user(cls.env, login="capp.supervisor",
                                       groups="sng_cycle_count.group_cycle_count_supervisor")
        cls.bodega = new_test_user(cls.env, login="capp.bodega", groups="sng_inventario_movil.group_contador")
        cls.otro = new_test_user(cls.env, login="capp.otro", groups="sng_inventario_movil.group_contador")
        cls.sin_grupo = new_test_user(cls.env, login="capp.singrupo", groups="base.group_user")
        cls.warehouse.cycle_supervisor_id = cls.supervisor
        cls.warehouse.cycle_calendar_id = cls.env["resource.calendar"].create(
            {"name": "Calendario cíclicos app", "tz": "America/Costa_Rica"})
        Dispositivo = cls.env["sng.inventario.dispositivo"].with_user(cls.bodega)
        cls.t1, cls.t2 = str(uuid.uuid4()), str(uuid.uuid4())
        Dispositivo.app_registrar_dispositivo(cls.t1, "Tableta cíclicos 1", "1.4.0")
        Dispositivo.app_registrar_dispositivo(cls.t2, "Tableta cíclicos 2", "1.4.0")
        cls.tableta1 = cls.env["sng.inventario.dispositivo"].search([("codigo", "=", cls.t1)])
        cls.tableta2 = cls.env["sng.inventario.dispositivo"].search([("codigo", "=", cls.t2)])

    def setUp(self):
        super().setUp()
        self.patch(self.env.registry["sng.cycle.count"], "_generate_discrepancy_reports", lambda s: True)

    def _quant(self, nombre="Artículo app", qty=10):
        product = self.env["product.product"].create({
            "name": nombre, "default_code": "REF-%s" % uuid.uuid4().hex[:6],
            "barcode": uuid.uuid4().hex[:12], "is_storable": True, "standard_price": 10,
        })
        self.env["stock.quant"]._update_available_quantity(product, self.stock, qty)
        return self.env["stock.quant"].search([("product_id", "=", product.id), ("location_id", "=", self.stock.id)])

    def _count(self, user=None, productos=2):
        vals = {"config_id": self.config.id, "count_date": fields.Date.today(),
                "warehouse_id": self.warehouse.id, "user_id": user.id if user else False,
                "line_ids": [Command.create({"quant_id": self._quant("Artículo %s" % i).id})
                             for i in range(productos)]}
        return self.env["sng.cycle.count"].with_user(self.supervisor).create(vals)

    def _api(self, usuario=None):
        return self.env["sng.cycle.count"].with_user(usuario or self.bodega)

    @staticmethod
    def _captura(line, qty, **extra):
        return dict({"uuid": str(uuid.uuid4()), "line_id": line.id, "qty": qty,
                     "fecha": "2026-12-09T15:30:00Z"}, **extra)

    def _registrar(self, count, capturas, tableta=None, usuario=None):
        return self._api(usuario).app_ciclico_registrar(count.id, capturas, tableta or self.t1)

    def _contar_todo(self, count, qty=10, tableta=None):
        return self._registrar(count, [self._captura(l, qty) for l in count.line_ids], tableta)

    def test_lista_solo_conteos_del_usuario_o_sin_operador(self):
        propio = self._count(self.bodega)
        ajeno = self._count(self.otro)
        libre = self._count()
        ids = [c["id"] for c in self._api().app_ciclicos(self.t1)]
        self.assertIn(propio.id, ids)
        self.assertIn(libre.id, ids)
        self.assertNotIn(ajeno.id, ids)
        resumen = next(c for c in self._api().app_ciclicos(self.t1) if c["id"] == propio.id)
        self.assertEqual((resumen["total"], resumen["pendientes"], resumen["reconteo"]), (2, 2, 0))
        with self.assertRaises(AccessError):
            self._api().app_ciclico_catalogo(ajeno.id, self.t1)

    def test_catalogo_es_ciego(self):
        count = self._count(self.bodega)
        catalogo = self._api().app_ciclico_catalogo(count.id, self.t1)
        self.assertEqual(len(catalogo["lineas"]), 2)
        for linea in catalogo["lineas"]:
            self.assertFalse({k for k in linea if "teor" in k or "theor" in k or "dif" in k})
            self.assertIsNone(linea["qty"])
            self.assertEqual(linea["estado"], "pendiente")
            self.assertTrue(linea["barcode"] and linea["referencia"])
        # Lo contado sí vuelve (para retomar el conteo), el teórico nunca.
        line = count.line_ids[0]
        self._registrar(count, [self._captura(line, 3)])
        linea = next(l for l in self._api().app_ciclico_catalogo(count.id, self.t1)["lineas"] if l["id"] == line.id)
        self.assertEqual((linea["estado"], linea["qty"]), ("contado", 3))

    def test_registrar_fija_cantidad_audita_tableta_y_es_idempotente(self):
        count = self._count(self.bodega)
        line = count.line_ids[0]
        captura = self._captura(line, 7)
        r = self._registrar(count, [captura])
        self.assertEqual(r["aceptadas"], [captura["uuid"]])
        self.assertEqual(r["ciclico"]["pendientes"], 1)
        self.assertEqual(count.state, "in_progress")
        self.assertEqual((line.counted_qty, line.state), (7, "counted"))
        self.assertEqual(line.last_counted_by_id, self.bodega)
        self.assertEqual(line.quant_id.quantity, 10, "Capturar no mueve existencias")
        auditoria = line.capture_ids.filtered(lambda c: c.event == "capture")
        self.assertEqual(len(auditoria), 1)
        self.assertEqual((auditoria.dispositivo_id, auditoria.sng_uuid), (self.tableta1, captura["uuid"]))
        self.assertEqual(line.last_dispositivo_id, self.tableta1)

        # Reenvío tras un corte: se acepta sin duplicar la captura.
        r = self._registrar(count, [captura])
        self.assertEqual(r["aceptadas"], [captura["uuid"]])
        self.assertEqual(len(line.capture_ids.filtered(lambda c: c.event == "capture")), 1)

        # Otra tableta corrige el total: manda la última y queda auditada.
        self._registrar(count, [self._captura(line, 8)], tableta=self.t2)
        self.assertEqual(line.counted_qty, 8)
        self.assertEqual(line.last_dispositivo_id, self.tableta2)
        self.assertEqual(len(line.capture_ids.filtered(lambda c: c.event == "capture")), 2)

    def test_rechazos_no_tumban_el_lote(self):
        count = self._count(self.bodega)
        otro_conteo = self._count()
        buena = self._captura(count.line_ids[0], 4)
        ajena = self._captura(otro_conteo.line_ids[0], 1)
        negativa = self._captura(count.line_ids[1], -1)
        invalida = self._captura(count.line_ids[1], "muchos")
        sin_uuid = self._captura(count.line_ids[1], 1, uuid="")
        r = self._registrar(count, [ajena, negativa, buena, invalida, sin_uuid])
        self.assertEqual(r["aceptadas"], [buena["uuid"]])
        self.assertEqual({x["uuid"] for x in r["rechazadas"]},
                         {ajena["uuid"], negativa["uuid"], invalida["uuid"], ""})
        self.assertEqual(count.line_ids[0].counted_qty, 4)
        self.assertEqual(count.line_ids[1].state, "pending")
        self.assertEqual(set(otro_conteo.line_ids.mapped("state")), {"pending"})

    def test_terminar_envia_a_jefatura(self):
        count = self._count(self.bodega)
        self._registrar(count, [self._captura(count.line_ids[0], 10)])
        with self.assertRaisesRegex(UserError, "Faltan 1"):
            self._api().app_ciclico_terminar(count.id, self.t1)
        self._registrar(count, [self._captura(count.line_ids[1], 0)])
        r = self._api().app_ciclico_terminar(count.id, self.t1)
        self.assertEqual(r["estado"], "pending_review")
        self.assertEqual(count.state, "pending_review")
        self.assertTrue(any("Tableta cíclicos 1" in (b or "") for b in count.message_ids.mapped("body")))
        self.assertNotIn(count.id, [c["id"] for c in self._api().app_ciclicos(self.t1)])
        # Otra tableta que también termina no falla; lo que llegue tarde se rechaza.
        self.assertEqual(self._api().app_ciclico_terminar(count.id, self.t2)["estado"], "pending_review")
        tarde = self._captura(count.line_ids[0], 5)
        r = self._registrar(count, [tarde])
        self.assertEqual([x["uuid"] for x in r["rechazadas"]], [tarde["uuid"]])
        self.assertEqual(count.line_ids[0].counted_qty, 10)

    def test_reconteo_vuelve_a_la_tableta_y_jefatura_puede_revisar(self):
        count = self._count(self.bodega)
        self._contar_todo(count, qty=9)
        self._api().app_ciclico_terminar(count.id, self.t1)
        line = count.line_ids[0]
        line.with_user(self.supervisor).write({"review_reason": "No cuadra con lo vendido."})
        line.with_user(self.supervisor).action_request_recount()
        self.assertEqual(count.state, "in_progress")

        resumen = next(c for c in self._api().app_ciclicos(self.t1) if c["id"] == count.id)
        self.assertEqual((resumen["pendientes"], resumen["reconteo"]), (1, 1))
        linea = next(l for l in self._api().app_ciclico_catalogo(count.id, self.t1)["lineas"] if l["id"] == line.id)
        self.assertEqual((linea["estado"], linea["reconteo"], linea["qty"]), ("pendiente", True, None))
        self.assertEqual(linea["motivo"], "No cuadra con lo vendido.")

        self._registrar(count, [self._captura(line, 10)], tableta=self.t2)
        self._api().app_ciclico_terminar(count.id, self.t2)
        self.assertEqual(count.state, "pending_review")
        # Jefatura (otro usuario) puede dar el visto bueno a lo capturado por la tableta.
        count.line_ids.with_user(self.supervisor).write({"review_reason": "Revisado en bodega."})
        count.line_ids.with_user(self.supervisor).action_review_approve()
        self.assertEqual(set(count.line_ids.mapped("review_state")), {"approved"})

    def test_acceso_tableta_y_usuario(self):
        count = self._count(self.bodega)
        with self.assertRaises(AccessError):
            self._api(self.sin_grupo).app_ciclicos(self.t1)
        with self.assertRaises(AccessError):
            self._api().app_ciclicos("no-registrada")
        with self.assertRaises(AccessError):
            self._api().app_ciclico_catalogo(999999999, self.t1)
        self.tableta2.active = False
        with self.assertRaises(AccessError):
            self._api().app_ciclico_catalogo(count.id, self.t2)
        with self.assertRaises(AccessError):
            self._registrar(count, [self._captura(count.line_ids[0], 1)], tableta=self.t2)

    def test_contexto_rpc_no_falsifica_la_tableta(self):
        """Un RPC solo puede mandar listas y textos en el contexto; la
        auditoría ignora lo que no sea un registro real de tableta."""
        count = self._count(self.bodega)
        line = count.line_ids[0]
        line.sudo().with_context(_sng_cycle_app_captura=[self.tableta1.id, "falso"]).write({"counted_qty": 2})
        captura = line.capture_ids.filtered(lambda c: c.event == "capture")
        self.assertFalse(captura.dispositivo_id)
        self.assertFalse(captura.sng_uuid)
