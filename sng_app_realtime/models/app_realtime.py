# -*- coding: utf-8 -*-
from odoo import api, models

CANAL = "regalarte_app"
TIPO_CLIENTE = "regalarte_app/cliente"
TIPO_CLIENTE_FUSIONADO = "regalarte_app/cliente_fusionado"
TIPO_LISTA = "regalarte_app/lista"


class SngAppRealtime(models.AbstractModel):
    """Punto único de envío de avisos a la app de ruteros.

    Los avisos viajan por el bus de Odoo (websocket) y se entregan al hacer
    commit de la transacción, así que si la operación falla no se avisa nada.
    Solo llevan IDs y nombres de campo: la app vuelve a leer por RPC.
    """

    _name = "sng.app.realtime"
    _description = "Avisos en tiempo real para App Ruteros"

    @api.model
    def _avisar(self, tipo, payload):
        self.env["bus.bus"]._sendone(CANAL, tipo, payload)

    @api.model
    def avisar_clientes(self, partner_ids, campos):
        ids = sorted({int(i) for i in partner_ids if i})
        if ids:
            self._avisar(TIPO_CLIENTE, {"partner_ids": ids, "campos": sorted(set(campos))})

    @api.model
    def avisar_clientes_fusionados(self, origen_ids, destino_id):
        ids = sorted({int(i) for i in origen_ids if i})
        if ids:
            self._avisar(
                TIPO_CLIENTE_FUSIONADO,
                {"partner_ids": ids, "destino_id": int(destino_id) if destino_id else False},
            )

    @api.model
    def avisar_listas(self, pricelist_ids, motivo):
        ids = sorted({int(i) for i in pricelist_ids if i})
        if ids:
            self._avisar(TIPO_LISTA, {"pricelist_ids": ids, "motivo": motivo})
