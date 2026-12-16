# -*- coding: utf-8 -*-
from odoo import models

# Campos del cliente que la app necesita al instante. En Odoo 18 la lista de
# precios se escribe en 'specific_property_product_pricelist' por debajo de
# 'property_product_pricelist'; se vigilan ambos.
CAMPOS_VIGILADOS = {
    "property_product_pricelist",
    "specific_property_product_pricelist",
    "sng_credit_blocked",
    "credit_blocking",
    "active",
}


class ResPartner(models.Model):
    _inherit = "res.partner"

    def write(self, vals):
        res = super().write(vals)
        campos = CAMPOS_VIGILADOS.intersection(vals)
        if campos and self:
            self.env["sng.app.realtime"].avisar_clientes(self.ids, campos)
        return res

    def unlink(self):
        ids = self.ids
        res = super().unlink()
        if ids:
            self.env["sng.app.realtime"].avisar_clientes_fusionados(ids, False)
        return res
