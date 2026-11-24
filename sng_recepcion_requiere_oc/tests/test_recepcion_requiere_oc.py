# -*- coding: utf-8 -*-
from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged, new_test_user


@tagged("post_install", "-at_install")
class TestRecepcionRequiereOC(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)
        cls.proveedores = cls.env.ref("stock.stock_location_suppliers")
        cls.clientes = cls.env.ref("stock.stock_location_customers")
        cls.product = cls.env["product.product"].create({
            "name": "Producto prueba recepción sin orden",
            "type": "consu",
            "is_storable": True,
            "standard_price": 100.0,
        })
        cls.bodeguero = new_test_user(
            cls.env, login="bodeguero_prueba_recepcion", groups="base.group_user,stock.group_stock_user")
        cls.autorizado = new_test_user(
            cls.env, login="autorizado_prueba_recepcion",
            groups="base.group_user,stock.group_stock_user,sng_recepcion_requiere_oc.group_recepcion_sin_orden_compra")
        cls.tipo_entrada = cls.env["stock.picking.type"].create({
            "name": "Entrada de prueba",
            "code": "incoming",
            "sequence_code": "TREC",
            "warehouse_id": cls.warehouse.id,
            "default_location_src_id": cls.proveedores.id,
            "default_location_dest_id": cls.warehouse.lot_stock_id.id,
        })

    def _entrada(self, origen, tipo=None):
        picking = self.env["stock.picking"].create({
            "picking_type_id": (tipo or self.tipo_entrada).id,
            "location_id": origen.id,
            "location_dest_id": self.warehouse.lot_stock_id.id,
            "move_ids": [Command.create({
                "name": self.product.display_name,
                "product_id": self.product.id,
                "product_uom_qty": 2,
                "product_uom": self.product.uom_id.id,
                "location_id": origen.id,
                "location_dest_id": self.warehouse.lot_stock_id.id,
            })],
        })
        picking.action_confirm()
        picking.move_ids.quantity = 2
        picking.move_ids.picked = True
        return picking

    def test_entrada_de_proveedor_sin_orden_se_bloquea(self):
        picking = self._entrada(self.proveedores)
        with self.assertRaises(UserError):
            picking.with_user(self.bodeguero)._action_done()
        self.assertNotEqual(picking.state, "done")

    def test_usuario_autorizado_puede_validar(self):
        picking = self._entrada(self.proveedores)
        picking.with_user(self.autorizado)._action_done()
        self.assertEqual(picking.state, "done")

    def test_tipo_de_operacion_exceptuado(self):
        self.tipo_entrada.permite_recepcion_sin_orden = True
        picking = self._entrada(self.proveedores)
        picking.with_user(self.bodeguero)._action_done()
        self.assertEqual(picking.state, "done")

    def test_devolucion_de_cliente_no_se_bloquea(self):
        picking = self._entrada(self.clientes)
        picking.with_user(self.bodeguero)._action_done()
        self.assertEqual(picking.state, "done")

    def test_recepcion_con_orden_de_compra_no_se_bloquea(self):
        proveedor = self.env["res.partner"].create({"name": "Proveedor prueba recepción"})
        orden = self.env["purchase.order"].create({
            "partner_id": proveedor.id,
            "order_line": [Command.create({
                "product_id": self.product.id, "product_qty": 2, "price_unit": 100.0,
            })],
        })
        orden.button_confirm()
        picking = orden.picking_ids
        self.assertTrue(picking)
        picking.move_ids.quantity = 2
        picking.move_ids.picked = True
        picking.with_user(self.bodeguero)._action_done()
        self.assertEqual(picking.state, "done")
