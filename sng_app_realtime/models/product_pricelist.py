# -*- coding: utf-8 -*-
from odoo import api, models

CAMPOS_LISTA = {"currency_id", "sng_use_custom_rate", "sng_custom_exchange_rate", "active", "name"}


class ProductPricelist(models.Model):
    _inherit = "product.pricelist"

    def write(self, vals):
        res = super().write(vals)
        campos = CAMPOS_LISTA.intersection(vals)
        if campos and self:
            self.env["sng.app.realtime"].avisar_listas(self.ids, "lista:" + ",".join(sorted(campos)))
        return res


class ProductPricelistItem(models.Model):
    _inherit = "product.pricelist.item"

    @api.model_create_multi
    def create(self, vals_list):
        items = super().create(vals_list)
        self.env["sng.app.realtime"].avisar_listas(items.pricelist_id.ids, "reglas")
        return items

    def write(self, vals):
        antes = self.pricelist_id.ids
        res = super().write(vals)
        self.env["sng.app.realtime"].avisar_listas(antes + self.pricelist_id.ids, "reglas")
        return res

    def unlink(self):
        listas = self.pricelist_id.ids
        res = super().unlink()
        self.env["sng.app.realtime"].avisar_listas(listas, "reglas")
        return res
