# -*- coding: utf-8 -*-
from odoo import api, models

CANAL = "regalarte_app"
TIPO_CLIENTE = "regalarte_app/cliente"
TIPO_CLIENTE_FUSIONADO = "regalarte_app/cliente_fusionado"
TIPO_LISTA = "regalarte_app/lista"

# Clave en cr.precommit.data donde se acumulan los avisos de la transacción.
_CLAVE = "sng_app_realtime.pendientes"


class SngAppRealtime(models.AbstractModel):
    """Punto único de envío de avisos a la app de ruteros.

    Los avisos de una misma transacción se acumulan y se envían juntos justo
    antes del commit: un solo aviso por tipo, con todos los IDs y campos. Así,
    por ejemplo, cambiar la lista de un cliente (que en Odoo 18 escribe
    'property_product_pricelist' y por debajo 'specific_property_product_pricelist')
    produce un único aviso. Si la transacción se revierte, no se avisa nada.
    Solo llevan IDs y nombres de campo: la app vuelve a leer por RPC.
    """

    _name = "sng.app.realtime"
    _description = "Avisos en tiempo real para App Ruteros"

    @api.model
    def _avisar(self, tipo, payload):
        self.env["bus.bus"]._sendone(CANAL, tipo, payload)

    # ── Acumulación por transacción ─────────────────────────────────────────

    @api.model
    def _pendientes(self):
        data = self.env.cr.precommit.data
        pendientes = data.get(_CLAVE)
        if pendientes is None:
            pendientes = data[_CLAVE] = {
                "clientes": set(),
                "campos": set(),
                "fusionados": {},  # destino_id (o False) -> set(origen_ids)
                "listas": set(),
                "motivos": set(),
            }
            self.env.cr.precommit.add(self._enviar_pendientes)
        return pendientes

    @api.model
    def _enviar_pendientes(self):
        pendientes = self.env.cr.precommit.data.pop(_CLAVE, None)
        if not pendientes:
            return
        if pendientes["clientes"]:
            self._avisar(TIPO_CLIENTE, {
                "partner_ids": sorted(pendientes["clientes"]),
                "campos": sorted(pendientes["campos"]),
            })
        for destino, origen in sorted(pendientes["fusionados"].items(), key=lambda kv: kv[0] or 0):
            self._avisar(TIPO_CLIENTE_FUSIONADO, {
                "partner_ids": sorted(origen),
                "destino_id": destino or False,
            })
        if pendientes["listas"]:
            self._avisar(TIPO_LISTA, {
                "pricelist_ids": sorted(pendientes["listas"]),
                "motivo": ",".join(sorted(pendientes["motivos"])),
            })

    # ── API usada por los modelos ───────────────────────────────────────────

    @api.model
    def avisar_clientes(self, partner_ids, campos):
        ids = {int(i) for i in partner_ids if i}
        if ids:
            pendientes = self._pendientes()
            pendientes["clientes"].update(ids)
            pendientes["campos"].update(campos)

    @api.model
    def avisar_clientes_fusionados(self, origen_ids, destino_id):
        ids = {int(i) for i in origen_ids if i}
        if ids:
            destino = int(destino_id) if destino_id else False
            self._pendientes()["fusionados"].setdefault(destino, set()).update(ids)

    @api.model
    def avisar_listas(self, pricelist_ids, motivo):
        ids = {int(i) for i in pricelist_ids if i}
        if ids:
            pendientes = self._pendientes()
            pendientes["listas"].update(ids)
            pendientes["motivos"].add(motivo)
