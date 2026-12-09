# -*- coding: utf-8 -*-
from odoo import Command, fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestTotalCrc(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company_currency = cls.company.currency_id
        cls.usd = cls.env.ref("base.USD")
        if cls.company_currency == cls.usd:
            cls.foreign = cls.env.ref("base.EUR")
        else:
            cls.foreign = cls.usd
        cls.foreign.active = True
        # 1 colón = 0.002 de la moneda extranjera (500 colones por unidad)
        cls.env["res.currency.rate"].search([
            ("currency_id", "=", cls.foreign.id),
            ("company_id", "in", [cls.company.id, False]),
            ("name", "=", fields.Date.today()),
        ]).unlink()
        cls.env["res.currency.rate"].create({
            "currency_id": cls.foreign.id,
            "company_id": cls.company.id,
            "name": fields.Date.today(),
            "rate": 0.002,
        })
        cls.pricelist_foreign = cls.env["product.pricelist"].create({
            "name": "Lista prueba moneda extranjera",
            "currency_id": cls.foreign.id,
            "company_id": cls.company.id,
        })
        cls.partner = cls.env["res.partner"].create({"name": "Cliente prueba total colones"})
        cls.product = cls.env["product.product"].create({
            "name": "Servicio prueba total colones",
            "type": "service",
            "list_price": 100.0,
            "taxes_id": [Command.clear()],
        })

    def _orden(self, pricelist=None, price=100.0, qty=2):
        vals = {
            "partner_id": self.partner.id,
            "company_id": self.company.id,
            "date_order": fields.Datetime.now(),
            "order_line": [Command.create({
                "product_id": self.product.id,
                "product_uom_qty": qty,
                "price_unit": price,
                "tax_id": [Command.clear()],
            })],
        }
        if pricelist:
            vals["pricelist_id"] = pricelist.id
        return self.env["sale.order"].create(vals)

    def test_orden_en_colones_no_cambia(self):
        order = self._orden(price=1000.0)
        self.assertEqual(order.currency_id, self.company_currency)
        self.assertEqual(order.amount_untaxed_company, order.amount_untaxed)
        self.assertEqual(order.amount_total_company, order.amount_total)

    def test_orden_en_dolares_se_convierte(self):
        order = self._orden(pricelist=self.pricelist_foreign, price=100.0, qty=2)
        self.assertEqual(order.currency_id, self.foreign)
        self.assertAlmostEqual(order.currency_rate, 0.002)
        self.assertEqual(order.amount_untaxed, 200.0)
        self.assertAlmostEqual(order.amount_untaxed_company, 100000.0)
        self.assertAlmostEqual(order.amount_total_company, 100000.0)

    def test_se_recalcula_al_cambiar_lineas(self):
        order = self._orden(pricelist=self.pricelist_foreign, price=100.0, qty=2)
        # Al cambiar la cantidad Odoo vuelve a tomar el precio de la lista; se fija a mano.
        order.order_line.write({"product_uom_qty": 3, "price_unit": 100.0})
        self.assertEqual(order.amount_untaxed, 300.0)
        self.assertAlmostEqual(order.amount_untaxed_company, 150000.0)

    def test_listado_suma_monedas_mezcladas(self):
        crc = self._orden(price=1000.0, qty=1)
        usd = self._orden(pricelist=self.pricelist_foreign, price=10.0, qty=1)
        orders = crc | usd
        result = self.env["sale.order"].read_group(
            [("id", "in", orders.ids)], ["amount_untaxed_company:sum"], [])
        self.assertAlmostEqual(result[0]["amount_untaxed_company"], 1000.0 + 5000.0)
