# -*- coding: utf-8 -*-
{
    "name": "SNG Return: reemplazo de devoluciones",
    "version": "18.0.1.0.0",
    "category": "Sales",
    "summary": "Campo \"Reemplaza a\" en la devolución: la entrada a bodega pasa al número nuevo",
    "description": """
        La app de ruteros crea la devolución (RET) y su entrada a bodega con ese número en
        el documento de origen. Cuando en oficina se cancela esa devolución y se rehace para
        emitir la nota de crédito, la entrada quedaba ligada al número viejo.

        Este módulo agrega "Reemplaza a" en la devolución. Al confirmar la nueva, las
        entradas a bodega de la devolución cancelada pasan al número nuevo y queda una nota
        en cada entrada. También agrega el botón "Entradas a bodega".
    """,
    "author": "SNG",
    "website": "https://www.sngcloud.com",
    "license": "LGPL-3",
    "depends": ["sng_return"],
    "data": [
        "views/sng_return_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
