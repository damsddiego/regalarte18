# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

GRUPOS_CIERRE = ("sales_team.group_sale_manager", "account.group_account_manager")


class SaleOrder(models.Model):
    _inherit = "sale.order"

    facturacion_cerrada = fields.Boolean(
        string="Facturación cerrada",
        copy=False,
        tracking=True,
        help="La orden se considera totalmente facturada aunque tenga cantidades pendientes. "
             "No permite crear facturas desde la orden.",
    )
    facturacion_cerrada_motivo = fields.Char(
        string="Motivo del cierre de facturación",
        copy=False,
        tracking=True,
    )

    def _check_puede_cerrar_facturacion(self):
        if self.env.is_superuser():
            return
        if not any(self.env.user.has_group(g) for g in GRUPOS_CIERRE):
            raise AccessError(_(
                "Solo un administrador de ventas o de contabilidad puede cerrar o reabrir "
                "la facturación de una orden."
            ))

    def write(self, vals):
        if "facturacion_cerrada" in vals:
            self._check_puede_cerrar_facturacion()
        return super().write(vals)

    def action_cerrar_facturacion(self):
        if self.filtered(lambda order: order.state != "sale"):
            raise UserError(_("Solo se puede cerrar la facturación de órdenes confirmadas."))
        self.write({"facturacion_cerrada": True})
        return True

    def action_reabrir_facturacion(self):
        self.write({"facturacion_cerrada": False})
        return True


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    @api.depends("order_id.facturacion_cerrada")
    def _compute_qty_to_invoice(self):
        super()._compute_qty_to_invoice()
        for line in self:
            if line.order_id.facturacion_cerrada:
                line.qty_to_invoice = 0

    @api.depends("order_id.facturacion_cerrada")
    def _compute_untaxed_amount_to_invoice(self):
        super()._compute_untaxed_amount_to_invoice()
        for line in self:
            if line.order_id.facturacion_cerrada:
                line.untaxed_amount_to_invoice = 0

    @api.depends("order_id.facturacion_cerrada")
    def _compute_invoice_status(self):
        super()._compute_invoice_status()
        for line in self:
            if line.order_id.facturacion_cerrada and line.state == "sale":
                line.invoice_status = "invoiced"
