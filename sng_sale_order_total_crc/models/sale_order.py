# -*- coding: utf-8 -*-
from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    company_currency_id = fields.Many2one(
        "res.currency",
        string="Moneda de la compañía",
        related="company_id.currency_id",
    )
    amount_untaxed_company = fields.Monetary(
        string="Subtotal ₡",
        compute="_compute_amounts_company",
        store=True,
        currency_field="company_currency_id",
        help="Subtotal sin impuestos convertido a la moneda de la compañía con el tipo de "
             "cambio de la fecha de la orden.",
    )
    amount_total_company = fields.Monetary(
        string="Total ₡",
        compute="_compute_amounts_company",
        store=True,
        currency_field="company_currency_id",
        help="Total con impuestos convertido a la moneda de la compañía con el tipo de "
             "cambio de la fecha de la orden.",
    )

    @api.depends("amount_untaxed", "amount_total", "currency_rate", "currency_id", "company_id")
    def _compute_amounts_company(self):
        for order in self:
            company_currency = order.company_id.currency_id
            if not order.currency_id or order.currency_id == company_currency:
                order.amount_untaxed_company = order.amount_untaxed
                order.amount_total_company = order.amount_total
                continue
            # currency_rate = unidades de la moneda de la orden por 1 de la compañía
            # (lo mismo que usa sale.report para convertir).
            rate = order.currency_rate or 1.0
            order.amount_untaxed_company = company_currency.round(order.amount_untaxed / rate)
            order.amount_total_company = company_currency.round(order.amount_total / rate)
