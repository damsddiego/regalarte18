# -*- coding: utf-8 -*-
{
    "name": "SNG Recepciones solo con orden de compra",
    "version": "18.0.1.0.0",
    "category": "Inventory/Inventory",
    "summary": "Impide validar entradas desde proveedor que no vienen de una orden de compra",
    "description": """
        Con la valoración automática de inventario, una entrada desde la ubicación de
        proveedores acredita la cuenta de inventario en tránsito y espera una factura de
        proveedor. Si no hay orden de compra, esa factura nunca llega y el saldo queda suelto.

        Este módulo bloquea la validación de esas entradas. Las devoluciones de clientes
        deben entrar por la operación "Retorno de Cliente" y la mercadería que aparece,
        por un ajuste de inventario.

        Excepciones: los usuarios del grupo "Recepciones sin orden de compra" y los tipos
        de operación marcados con "Permitir entradas sin orden de compra".
    """,
    "author": "SNG",
    "website": "https://www.sngcloud.com",
    "license": "LGPL-3",
    "depends": ["purchase_stock"],
    "data": [
        "security/security.xml",
        "views/stock_picking_type_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
