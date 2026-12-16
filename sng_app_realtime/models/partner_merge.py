# -*- coding: utf-8 -*-
from odoo import models


class MergePartnerAutomatic(models.TransientModel):
    _inherit = "base.partner.merge.automatic.wizard"

    def _merge(self, partner_ids, dst_partner=None, extra_checks=True):
        partners = self.env["res.partner"].browse(partner_ids).exists()
        res = super()._merge(partner_ids, dst_partner=dst_partner, extra_checks=extra_checks)
        sobrevive = (dst_partner or partners[-1:]).exists() if partners else dst_partner
        origen = [p for p in partners.ids if not sobrevive or p != sobrevive.id]
        self.env["sng.app.realtime"].avisar_clientes_fusionados(
            origen, sobrevive.id if sobrevive else False
        )
        return res
