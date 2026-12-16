# -*- coding: utf-8 -*-
{
    "name": "Avisos en tiempo real para App Ruteros",
    "version": "18.0.1.0.0",
    "author": "SNG Cloud",
    "website": "https://sngcloud.com",
    "category": "Sales",
    "summary": "Publica en el bus de Odoo los cambios de clientes y listas de precio que la app de ruteros debe recibir al instante",
    "description": """
        Envía avisos por el canal de bus 'regalarte_app' cuando cambian:
        - la lista de precios, el bloqueo de crédito o el estado activo de un cliente;
        - la fusión o eliminación de un cliente;
        - la moneda, el tipo de cambio fijo o las reglas de una lista de precios.
        Los avisos llevan solo IDs; la app vuelve a leer los datos por RPC.
    """,
    "depends": ["bus", "product", "sale"],
    "data": [],
    "license": "LGPL-3",
    "application": False,
    "installable": True,
}
