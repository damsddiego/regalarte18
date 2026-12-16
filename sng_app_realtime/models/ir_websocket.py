# -*- coding: utf-8 -*-
from odoo import models

from .app_realtime import CANAL


class IrWebsocket(models.AbstractModel):
    _inherit = "ir.websocket"

    def _build_bus_channel_list(self, channels):
        # Solo usuarios internos pueden escuchar el canal de la app.
        channels = [c for c in channels if c != CANAL]
        if self.env.user and self.env.user._is_internal():
            channels.append(CANAL)
        return super()._build_bus_channel_list(channels)
