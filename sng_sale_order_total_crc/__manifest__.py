# -*- coding: utf-8 -*-
{
    "name": "SNG Totales en colones en órdenes de venta",
    "version": "18.0.1.0.0",
    "category": "Sales",
    "summary": "Subtotal y total de la orden convertidos a colones para que el listado sume órdenes en dólares",
    "description": """
        Odoo no suma en el listado de órdenes los montos de órdenes en monedas distintas:
        si hay una orden en dólares, el total de la columna Subtotal sale vacío ("—").

        Este módulo agrega las columnas "Subtotal ₡" y "Total ₡" (moneda de la compañía),
        convertidas con el tipo de cambio de la fecha de la orden, igual que el Análisis de
        ventas de Odoo. Así el filtro de pendientes por facturar muestra la suma completa.
    """,
    "author": "SNG",
    "website": "https://www.sngcloud.com",
    "license": "LGPL-3",
    "depends": ["sale"],
    "data": [
        "views/sale_order_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
