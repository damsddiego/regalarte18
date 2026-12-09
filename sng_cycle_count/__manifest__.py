# -*- coding: utf-8 -*-
{
    "name": "Conteos Cíclicos Diarios",
    "version": "18.0.3.1.0",
    "category": "Inventory",
    "summary": "Automatización de conteos cíclicos diarios con selección inteligente y conciliación en tiempo real",
    "author": "SNG",
    "license": "AGPL-3",
    # sng_inventario_movil: las tabletas de la app capturan los cíclicos (conteo ciego).
    "depends": ["stock", "product", "mail", "report_xlsx", "sng_analisis_compras",
                "resource", "sng_inventory_adjustment_history", "sng_inventario_movil"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/sequence.xml",
        "data/ir_cron.xml",
        "data/mail_data.xml",
        "views/cycle_count_config_views.xml",
        "wizard/cycle_count_return_wizard_views.xml",
        "wizard/cycle_count_add_product_wizard_views.xml",
        "views/cycle_count_views.xml",
        "views/cycle_control_views.xml",
        "report/report_discrepancy_pdf.xml",
        "report/report_actions.xml",
    ],
    "application": False,
    "installable": True,
}
