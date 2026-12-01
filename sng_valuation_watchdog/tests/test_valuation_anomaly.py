# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import Command, fields
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestValuationAnomaly(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.watchdog = cls.env["sng.valuation.watchdog"]
        cls.Anomaly = cls.env["sng.valuation.anomaly"]
        cls.stock_loc = cls.env["stock.warehouse"].search(
            [("company_id", "=", cls.company.id)], limit=1
        ).lot_stock_id
        cls.product = cls.env["product.product"].create({
            "name": "Prueba vigilante margen",
            "default_code": "TEST-VIG-MARGEN",
            "type": "consu",
            "is_storable": True,
            "list_price": 100.0,
            "standard_price": 90.0,
        })
        cls.product_cero = cls.env["product.product"].create({
            "name": "Prueba vigilante costo cero",
            "default_code": "TEST-VIG-CERO",
            "type": "consu",
            "is_storable": True,
            "list_price": 100.0,
            "standard_price": 0.0,
        })
        Quant = cls.env["stock.quant"]
        Quant._update_available_quantity(cls.product, cls.stock_loc, 10)
        Quant._update_available_quantity(cls.product_cero, cls.stock_loc, 5)

    def _lines(self, product, anomaly_type):
        return self.Anomaly.search([
            ("product_id", "=", product.id),
            ("anomaly_type", "=", anomaly_type),
            ("company_id", "=", self.company.id),
        ])

    def test_margen_detectado_y_resuelto(self):
        self.watchdog._refresh_anomalies(self.company, 0.8)
        line = self._lines(self.product, "margen")
        self.assertEqual(len(line), 1)
        self.assertEqual(line.qty_fisica, 10)
        self.assertEqual(line.costo, 90.0)
        self.assertAlmostEqual(line.margen_pct, 90.0)
        self.assertEqual(line.first_seen, fields.Date.context_today(line))

        self.product.list_price = 1000.0
        self.watchdog._refresh_anomalies(self.company, 0.8)
        self.assertFalse(self._lines(self.product, "margen"))

    def test_first_seen_se_conserva(self):
        self.watchdog._refresh_anomalies(self.company, 0.8)
        line = self._lines(self.product, "margen")
        old = fields.Date.context_today(line) - timedelta(days=10)
        line.first_seen = old
        self.watchdog._refresh_anomalies(self.company, 0.8)
        line = self._lines(self.product, "margen")
        self.assertEqual(len(line), 1)
        self.assertEqual(line.first_seen, old)
        self.assertEqual(line.dias, 10)

    def test_costo_cero(self):
        self.watchdog._refresh_anomalies(self.company, 0.8)
        line = self._lines(self.product_cero, "costo_cero")
        self.assertEqual(len(line), 1)
        self.assertEqual(line.qty_fisica, 5)

    def test_boton_actualizar(self):
        action = self.Anomaly.action_refresh()
        self.assertEqual(action.get("tag"), "reload")
        self.assertTrue(self._lines(self.product, "margen"))

    def test_cron_genera_correo_con_enlace(self):
        icp = self.env["ir.config_parameter"].sudo()
        icp.set_param("sng_valuation_watchdog.email_to", "prueba@example.com")
        icp.set_param("sng_valuation_watchdog.max_rows", "100000")  # que la fila de prueba no quede cortada
        self.watchdog.cron_run_checks()
        mail = self.env["mail.mail"].search(
            [("email_to", "=", "prueba@example.com")], order="id desc", limit=1
        )
        self.assertTrue(mail)
        self.assertIn("TEST-VIG-MARGEN", mail.body_html)
        self.assertIn("action-sng_valuation_watchdog.action_valuation_anomaly", mail.body_html)

    def _producto_valoracion_automatica(self):
        categ = self.env["product.category"].search([("property_valuation", "=", "real_time")], limit=1)
        if not categ or not self.company.anglo_saxon_accounting:
            self.skipTest("La base no tiene valoración automática con esquema anglosajón.")
        return self.env["product.product"].create({
            "name": "Prueba vigilante nota de crédito",
            "default_code": "TEST-VIG-NC",
            "type": "consu",
            "is_storable": True,
            "categ_id": categ.id,
            "list_price": 1000.0,
            "standard_price": 400.0,
        })

    def test_nota_de_credito_sin_entrada_a_bodega(self):
        product = self._producto_valoracion_automatica()
        partner = self.env["res.partner"].create({"name": "Cliente prueba vigilante NC"})
        if "frm_ws_ambiente" in self.company._fields:
            # Sin factura electrónica: la prueba solo necesita el asiento de la nota de crédito.
            self.company.frm_ws_ambiente = "disabled"
        nota = self.env["account.move"].create({
            "move_type": "out_refund",
            "partner_id": partner.id,
            "invoice_date": fields.Date.context_today(self.watchdog),
            "invoice_origin": "RET/PRUEBA/0001",
            "invoice_line_ids": [Command.create({
                "product_id": product.id, "quantity": 3, "price_unit": 1000.0, "tax_ids": [],
            })],
        })
        nota.action_post()
        self.assertTrue(nota.line_ids.filtered(lambda l: l.display_type == "cogs"))

        self.watchdog._refresh_anomalies(self.company, 0.8)
        line = self._lines(product, "nc_sin_entrada")
        self.assertEqual(len(line), 1)
        self.assertEqual(line.qty_valorada, 3)
        self.assertEqual(line.qty_fisica, 0)
        self.assertEqual(line.diferencia, 3)
        self.assertAlmostEqual(line.valor, 1200.0, places=2)
        self.assertIn("RET/PRUEBA/0001", line.reference)

        # Entra a bodega solo una parte: sigue faltando el resto.
        self._entrada_desde_cliente(product, 1, "RET/PRUEBA/0001", partner)
        self.watchdog._refresh_anomalies(self.company, 0.8)
        line = self._lines(product, "nc_sin_entrada")
        self.assertEqual(line.diferencia, 2)
        self.assertAlmostEqual(line.valor, 800.0, places=2)

        # Entra mercadería de OTRO cliente: no cuenta para esta nota de crédito.
        otro = self.env["res.partner"].create({"name": "Otro cliente prueba vigilante NC"})
        self._entrada_desde_cliente(product, 5, "RET/PRUEBA/0002", otro)
        self.watchdog._refresh_anomalies(self.company, 0.8)
        self.assertEqual(self._lines(product, "nc_sin_entrada").diferencia, 2)

        # Entra el resto con OTRO número de devolución del mismo cliente: la anomalía desaparece.
        self._entrada_desde_cliente(product, 2, "RET/PRUEBA/0009", partner)
        self.watchdog._refresh_anomalies(self.company, 0.8)
        self.assertFalse(self._lines(product, "nc_sin_entrada"))

    def _entrada_desde_cliente(self, product, qty, origin, partner):
        warehouse = self.env["stock.warehouse"].search([("company_id", "=", self.company.id)], limit=1)
        picking = self.env["stock.picking"].create({
            "picking_type_id": warehouse.in_type_id.id,
            "location_id": self.env.ref("stock.stock_location_customers").id,
            "location_dest_id": self.stock_loc.id,
            "origin": origin,
            "partner_id": partner.id,
            "move_ids": [Command.create({
                "name": product.display_name,
                "product_id": product.id,
                "product_uom_qty": qty,
                "product_uom": product.uom_id.id,
                "location_id": self.env.ref("stock.stock_location_customers").id,
                "location_dest_id": self.stock_loc.id,
            })],
        })
        picking.action_confirm()
        picking.move_ids.quantity = qty
        picking.move_ids.picked = True
        picking._action_done()
        self.assertEqual(picking.state, "done")
        return picking

    def _documento_cliente(self, move_type, partner, product, qty):
        doc = self.env["account.move"].create({
            "move_type": move_type,
            "partner_id": partner.id,
            "invoice_date": fields.Date.context_today(self.watchdog),
            "invoice_line_ids": [Command.create({
                "product_id": product.id, "quantity": qty, "price_unit": 1000.0, "tax_ids": [],
            })],
        })
        doc.action_post()
        return doc

    def test_refactura_a_mano_cubre_la_nota_de_credito(self):
        product = self._producto_valoracion_automatica()
        partner = self.env["res.partner"].create({"name": "Cliente prueba refactura"})
        if "frm_ws_ambiente" in self.company._fields:
            self.company.frm_ws_ambiente = "disabled"
        self.env["stock.quant"]._update_available_quantity(product, self.stock_loc, 10)

        self._documento_cliente("out_refund", partner, product, 3)
        self.watchdog._refresh_anomalies(self.company, 0.8)
        self.assertEqual(self._lines(product, "nc_sin_entrada").diferencia, 3)

        # Se vuelve a facturar a mano: no hay mercadería que devolver.
        self._documento_cliente("out_invoice", partner, product, 3)
        self.watchdog._refresh_anomalies(self.company, 0.8)
        self.assertFalse(self._lines(product, "nc_sin_entrada"))

        # Si esa factura a mano tiene su propio despacho sin orden, ya no cubre la nota.
        clientes = self.env.ref("stock.stock_location_customers")
        warehouse = self.env["stock.warehouse"].search([("company_id", "=", self.company.id)], limit=1)
        picking = self.env["stock.picking"].create({
            "picking_type_id": warehouse.out_type_id.id,
            "location_id": self.stock_loc.id,
            "location_dest_id": clientes.id,
            "partner_id": partner.id,
            "move_ids": [Command.create({
                "name": product.display_name, "product_id": product.id, "product_uom_qty": 3,
                "product_uom": product.uom_id.id, "location_id": self.stock_loc.id,
                "location_dest_id": clientes.id,
            })],
        })
        picking.action_confirm()
        picking.move_ids.quantity = 3
        picking.move_ids.picked = True
        picking._action_done()
        self.watchdog._refresh_anomalies(self.company, 0.8)
        self.assertEqual(self._lines(product, "nc_sin_entrada").diferencia, 3)
