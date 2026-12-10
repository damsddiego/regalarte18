# -*- coding: utf-8 -*-
from odoo import api, models, _
from odoo.exceptions import UserError


class StockReturnPicking(models.TransientModel):
    _inherit = "stock.return.picking"

    def _sng_check_transferencia_validada(self):
        for wizard in self:
            picking = wizard.picking_id
            if picking and not picking._can_return():
                raise UserError(_(
                    "La transferencia %(nombre)s no se ha validado, así que la mercadería no se ha "
                    "movido y no hay nada que devolver.\n\n"
                    "Si el pedido ya no va, cancele la transferencia. Devolverla ingresaría de "
                    "nuevo una mercadería que nunca salió de la bodega.",
                    nombre=picking.name,
                ))

    @api.depends("picking_id")
    def _compute_moves_locations(self):
        self._sng_check_transferencia_validada()
        return super()._compute_moves_locations()

    def _create_return(self):
        self._sng_check_transferencia_validada()
        return super()._create_return()
