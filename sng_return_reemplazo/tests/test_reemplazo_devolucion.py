# -*- coding: utf-8 -*-
from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestReemplazoDevolucion(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.groups_id = [Command.link(cls.env.ref("sng_return.group_sng_return_supervisor").id)]
        cls.partner = cls.env["res.partner"].create({"name": "Cliente prueba reemplazo", "customer_rank": 1})
        cls.otro = cls.env["res.partner"].create({"name": "Otro cliente prueba reemplazo", "customer_rank": 1})
        cls.reason = cls.env["sng.return.reason"].search([], limit=1) or cls.env["sng.return.reason"].create(
            {"name": "Motivo de prueba"})
        cls.product = cls.env["product.product"].create({
            "name": "Producto prueba reemplazo", "type": "consu", "is_storable": True})
        cls.warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)

    def _devolucion(self, partner=None, **vals):
        return self.env["sng.return"].create({
            "partner_id": (partner or self.partner).id, "reason_id": self.reason.id, **vals})

    def _entrada(self, devolucion, clave=None):
        clientes = self.env.ref("stock.stock_location_customers")
        picking = self.env["stock.picking"].create({
            "picking_type_id": self.warehouse.in_type_id.id,
            "location_id": clientes.id,
            "location_dest_id": self.warehouse.lot_stock_id.id,
            "partner_id": devolucion.partner_id.id,
            "origin": devolucion.name,
            "sng_idempotency_key": clave,
            "move_ids": [Command.create({
                "name": self.product.display_name, "product_id": self.product.id, "product_uom_qty": 3,
                "product_uom": self.product.uom_id.id, "location_id": clientes.id,
                "location_dest_id": self.warehouse.lot_stock_id.id})],
        })
        picking.action_confirm()
        picking.move_ids.quantity = 3
        picking.move_ids.picked = True
        picking._action_done()
        return picking

    def test_la_entrada_pasa_a_la_devolucion_nueva(self):
        vieja = self._devolucion()
        clave = "retc:%s" % vieja.name
        picking = self._entrada(vieja, clave)
        self.assertEqual(vieja.picking_count, 1)
        vieja.state = "cancelled"

        nueva = self._devolucion(replaces_id=vieja.id)
        self.assertEqual(picking.origin, vieja.name, "En borrador todavía no se traslada")
        nueva.state = "confirmed"

        self.assertEqual(picking.origin, nueva.name)
        self.assertEqual(picking.sng_idempotency_key, clave, "La clave de la app no cambia")
        # picking_ids no tiene dependencias: en pantalla se calcula en cada carga; aquí se limpia el caché.
        self.env.invalidate_all()
        self.assertEqual(nueva.picking_ids, picking)
        self.assertEqual(vieja.picking_count, 0)
        self.assertEqual(vieja.replaced_by_ids, nueva)
        # Un reenvío de la app con la misma clave sigue devolviendo la entrada existente.
        repetida = self.env["stock.picking"].create({
            "picking_type_id": self.warehouse.in_type_id.id,
            "location_id": picking.location_id.id,
            "location_dest_id": picking.location_dest_id.id,
            "origin": vieja.name,
            "sng_idempotency_key": clave,
        })
        self.assertEqual(repetida, picking)

    def test_hay_que_cancelar_la_anterior_primero(self):
        vieja = self._devolucion()
        vieja.state = "confirmed"
        nueva = self._devolucion(replaces_id=vieja.id)
        with self.assertRaises(UserError):
            nueva.state = "confirmed"

    def test_no_se_reemplaza_la_de_otro_cliente(self):
        ajena = self._devolucion(partner=self.otro)
        ajena.state = "cancelled"
        with self.assertRaises(ValidationError):
            self._devolucion(replaces_id=ajena.id)

    def test_la_reemplazada_no_se_puede_reactivar(self):
        vieja = self._devolucion()
        vieja.state = "cancelled"
        nueva = self._devolucion(replaces_id=vieja.id)
        nueva.state = "confirmed"
        with self.assertRaises(UserError):
            vieja.action_set_to_draft()
        nueva.state = "cancelled"
        vieja.action_set_to_draft()
        self.assertEqual(vieja.state, "draft")
