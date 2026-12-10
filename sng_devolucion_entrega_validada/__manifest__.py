# -*- coding: utf-8 -*-
{
    "name": "SNG Devoluciones solo de entregas validadas",
    "version": "18.0.1.0.0",
    "category": "Inventory/Inventory",
    "summary": "Impide devolver una transferencia que todavía no se ha validado",
    "description": """
        Odoo permite usar el botón Devolver en cualquier entrega de una orden de venta,
        aunque la entrega no se haya validado. La devolución de una entrega que nunca
        salió vuelve a ingresar mercadería que no se movió: duplica la existencia y,
        con la valoración automática, la registra al precio de venta porque la entrega
        de origen no tiene costo.

        Este módulo deja el botón Devolver solo en transferencias en estado Hecho y
        bloquea la creación de la devolución en cualquier otro estado. Si el pedido ya
        no va, la entrega se cancela.
    """,
    "author": "SNG",
    "website": "https://www.sngcloud.com",
    "license": "LGPL-3",
    "depends": ["sale_stock", "stock_account"],
    "data": [
        "views/stock_picking_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
