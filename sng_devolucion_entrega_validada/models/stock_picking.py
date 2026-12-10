# -*- coding: utf-8 -*-
from odoo import models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _can_return(self):
        """Solo se devuelve lo que ya se validó.

        sale_stock lo permite para cualquier transferencia con orden de venta; aquí se
        ignora esa excepción porque devolver una entrega que no salió crea existencia.
        """
        self.ensure_one()
        return self.state == "done"
