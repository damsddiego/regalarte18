# -*- coding: utf-8 -*-
from lxml import etree

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDevolucionEntregaValidada(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)
        cls.clientes = cls.env.ref("stock.stock_location_customers")
        cls.stock = cls.warehouse.lot_stock_id
        cls.product = cls.env["product.product"].create({
            "name": "Producto prueba devolución sin validar",
            "type": "consu",
            "is_storable": True,
            "standard_price": 100.0,
            "list_price": 300.0,
        })
        cls.env["stock.quant"]._update_available_quantity(cls.product, cls.stock, 20)
        cls.orden = cls.env["sale.order"].search([("state", "=", "sale")], limit=1)

    def _entrega(self):
        """Entrega reservada y ligada a una orden de venta, como las que se devolvían por error."""
        grupo = self.env["procurement.group"].create({"name": "PRUEBA-DEV", "sale_id": self.orden.id})
        picking = self.env["stock.picking"].create({
            "picking_type_id": self.warehouse.out_type_id.id,
            "location_id": self.stock.id,
            "location_dest_id": self.clientes.id,
            "group_id": grupo.id,
            "move_ids": [Command.create({
                "name": self.product.display_name,
                "product_id": self.product.id,
                "product_uom_qty": 5,
                "product_uom": self.product.uom_id.id,
                "location_id": self.stock.id,
                "location_dest_id": self.clientes.id,
                "group_id": grupo.id,
            })],
        })
        picking.action_confirm()
        picking.action_assign()
        return picking

    def _asistente(self, picking):
        return self.env["stock.return.picking"].with_context(
            active_id=picking.id, active_ids=picking.ids, active_model="stock.picking",
        ).create({"picking_id": picking.id})

    def test_entrega_sin_validar_no_se_puede_devolver(self):
        picking = self._entrega()
        self.assertTrue(picking.sale_id, "La entrega de prueba debe quedar ligada a una orden de venta")
        self.assertEqual(picking.state, "assigned")
        self.assertFalse(picking._can_return())
        existencia = self.product.qty_available
        with self.assertRaises(UserError):
            self._asistente(picking)
        self.assertEqual(self.product.qty_available, existencia)
        self.assertFalse(self.env["stock.picking"].search([("return_id", "=", picking.id)]))

    def test_entrega_cancelada_no_se_puede_devolver(self):
        picking = self._entrega()
        picking.action_cancel()
        with self.assertRaises(UserError):
            self._asistente(picking)

    def test_entrega_validada_si_se_puede_devolver(self):
        picking = self._entrega()
        picking.move_ids.quantity = 5
        picking.move_ids.picked = True
        picking._action_done()
        self.assertEqual(picking.state, "done")
        self.assertTrue(picking._can_return())
        wizard = self._asistente(picking)
        wizard.product_return_moves.quantity = 2
        devolucion = self.env["stock.picking"].browse(wizard.action_create_returns()["res_id"])
        self.assertEqual(devolucion.return_id, picking)
        self.assertEqual(devolucion.move_ids.product_uom_qty, 2)

    def test_boton_devolver_solo_en_hecho(self):
        arch = etree.fromstring(self.env["stock.picking"].get_view(view_type="form")["arch"])
        accion = self.env.ref("stock.act_stock_return_picking")
        botones = arch.xpath("//button[@name='%s']" % accion.id)
        self.assertTrue(botones)
        for boton in botones:
            self.assertEqual(boton.get("invisible"), "state != 'done'")
