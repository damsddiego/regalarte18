# -*- coding: utf-8 -*-
{
    "name": "SNG Cierre de facturación de órdenes de venta",
    "version": "18.0.1.0.0",
    "category": "Sales",
    "summary": "Marca una orden de venta como cerrada para facturación aunque tenga cantidades pendientes",
    "description": """
        Agrega la casilla "Facturación cerrada" en la orden de venta. Una orden cerrada deja de
        aparecer "por facturar" y no permite crear facturas desde la orden.

        Sirve para las órdenes cuya mercadería se facturó a mano, sin ligar la factura a la
        orden. Con la valoración automática de inventario, facturar esas órdenes de nuevo
        duplicaría el costo de ventas.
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
