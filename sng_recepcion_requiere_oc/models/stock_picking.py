# -*- coding: utf-8 -*-
from odoo import fields, models, _
from odoo.exceptions import UserError

GRUPO_EXCEPCION = "sng_recepcion_requiere_oc.group_recepcion_sin_orden_compra"


class StockPickingType(models.Model):
    _inherit = "stock.picking.type"

    permite_recepcion_sin_orden = fields.Boolean(
        string="Permitir entradas sin orden de compra",
        help="Si está marcado, este tipo de operación puede validar entradas desde la "
             "ubicación de proveedores aunque no vengan de una orden de compra.",
    )


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _sng_recepciones_sin_orden(self):
        """Entradas de mercadería almacenable desde proveedores que no vienen de una orden de compra."""
        return self.filtered(
            lambda picking: picking.location_id.usage == "supplier"
            and picking.location_dest_id.usage != "supplier"
            and not picking.picking_type_id.permite_recepcion_sin_orden
            and not picking.move_ids.purchase_line_id
            and any(move.product_id.is_storable for move in picking.move_ids if move.state != "cancel")
        )

    def _action_done(self):
        if not self.env.is_superuser() and not self.env.user.has_group(GRUPO_EXCEPCION):
            bloqueadas = self._sng_recepciones_sin_orden()
            if bloqueadas:
                raise UserError(_(
                    "No se puede validar %(nombres)s: es una entrada desde proveedores sin orden de compra.\n\n"
                    "• Si es una devolución de un cliente, use la operación \"Retorno de Cliente\" de la bodega "
                    "y ponga en el documento de origen el número de la devolución o de la nota de crédito.\n"
                    "• Si es mercadería que apareció o un cambio de código, haga un ajuste de inventario.\n"
                    "• Si es una compra, cree primero la orden de compra y reciba desde ahí.\n\n"
                    "Con la valoración automática, una entrada de proveedor sin orden deja un saldo en la "
                    "cuenta de inventario en tránsito que ninguna factura va a cerrar.",
                    nombres=", ".join(bloqueadas.mapped(lambda p: p.name or _("la recepción"))),
                ))
        return super()._action_done()
