# -*- coding: utf-8 -*-
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestCierreFacturacion(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Cliente prueba cierre facturación"})
        cls.product = cls.env["product.product"].create({
            "name": "Servicio prueba cierre facturación",
            "type": "service",
            "invoice_policy": "order",
            "list_price": 1000.0,
        })

    def _orden_confirmada(self):
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [Command.create({"product_id": self.product.id, "product_uom_qty": 3})],
        })
        order.action_confirm()
        return order

    def test_cerrar_deja_la_orden_facturada_y_bloquea_la_factura(self):
        order = self._orden_confirmada()
        self.assertEqual(order.invoice_status, "to invoice")
        self.assertEqual(order.order_line.qty_to_invoice, 3)

        order.action_cerrar_facturacion()

        self.assertTrue(order.facturacion_cerrada)
        self.assertEqual(order.order_line.qty_to_invoice, 0)
        self.assertEqual(order.order_line.untaxed_amount_to_invoice, 0)
        self.assertEqual(order.order_line.invoice_status, "invoiced")
        self.assertEqual(order.invoice_status, "invoiced")
        with self.assertRaises(UserError):
            order._create_invoices()

    def test_reabrir_devuelve_lo_pendiente(self):
        order = self._orden_confirmada()
        order.action_cerrar_facturacion()

        order.action_reabrir_facturacion()

        self.assertFalse(order.facturacion_cerrada)
        self.assertEqual(order.order_line.qty_to_invoice, 3)
        self.assertEqual(order.invoice_status, "to invoice")
        invoice = order._create_invoices()
        self.assertEqual(invoice.invoice_line_ids.quantity, 3)

    def test_solo_ordenes_confirmadas(self):
        order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [Command.create({"product_id": self.product.id, "product_uom_qty": 1})],
        })
        with self.assertRaises(UserError):
            order.action_cerrar_facturacion()

    def test_vendedor_sin_permiso_no_puede_cerrar(self):
        order = self._orden_confirmada()
        vendedor = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Vendedor prueba cierre",
            "login": "vendedor_prueba_cierre_facturacion",
            "groups_id": [Command.set([
                self.env.ref("base.group_user").id,
                self.env.ref("sales_team.group_sale_salesman_all_leads").id,
            ])],
        })
        with self.assertRaises(AccessError):
            order.with_user(vendedor).action_cerrar_facturacion()
        with self.assertRaises(AccessError):
            order.with_user(vendedor).write({"facturacion_cerrada": True})
        self.assertFalse(order.facturacion_cerrada)
