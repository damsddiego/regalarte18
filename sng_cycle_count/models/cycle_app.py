# -*- coding: utf-8 -*-
"""API de la app de inventario móvil para capturar conteos cíclicos.

Mismo esquema que ``sng.inventario.sesion`` (sng_inventario_movil): las
tabletas comparten un usuario de Odoo y cada llamada trae el código de la
tableta, que es lo que identifica quién contó. Se valida usuario (grupo
Contador de la app) y tableta, y luego se trabaja con ``sudo``.

El conteo es ciego: la tableta recibe los productos a contar y lo que ella
misma (u otra tableta) ya contó, nunca la cantidad del sistema.

La tableta envía el total contado de cada línea; cada envío lleva un uuid y
reenviarlo no duplica la captura. Escribir ``counted_qty`` en la línea hace
todo lo demás (estado, auditoría, plazos y proyección al quant), igual que
cuando se captura en Odoo."""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.float_utils import float_compare

ESTADOS_CAPTURA = ("draft", "in_progress")


class CycleCountApp(models.Model):
    _inherit = "sng.cycle.count"

    def _app_dominio(self):
        return [
            ("state", "in", ESTADOS_CAPTURA),
            ("company_id", "in", self.env.user.company_ids.ids),
            ("user_id", "in", [False, self.env.uid]),
        ]

    @api.model
    def _app_ciclico(self, count_id, dispositivo):
        """(conteo, tableta) validados. El conteo debe ser del usuario de la
        app o no tener operador; puede estar en cualquier estado."""
        tableta = self.env["sng.inventario.dispositivo"]._app_dispositivo(dispositivo)
        try:
            count = self.sudo().browse(int(count_id)).exists()
        except (TypeError, ValueError):
            count = self.sudo().browse()
        if not count or count.company_id not in self.env.user.company_ids \
                or (count.user_id and count.user_id.id != self.env.uid):
            raise AccessError(_("El conteo cíclico no existe o no está asignado a este usuario."))
        return count, tableta

    def _app_lineas(self):
        self.ensure_one()
        return self.line_ids.filtered(lambda l: l.state != "cancelled").sorted(
            lambda l: (l.location_id.complete_name or "", l.product_id.display_name or "", l.id))

    def _app_resumen(self):
        self.ensure_one()
        lineas = self._app_lineas()
        pendientes = lineas.filtered(lambda l: l.state == "pending")
        return {
            "id": self.id,
            "nombre": self.name,
            "fecha": fields.Date.to_string(self.count_date) if self.count_date else "",
            "bodega": self.warehouse_id.name or "",
            "estado": self.state,
            "total": len(lineas),
            "pendientes": len(pendientes),
            "reconteo": len(pendientes.filtered(lambda l: l.review_state == "recount")),
        }

    @api.model
    def app_ciclicos(self, dispositivo):
        """Conteos cíclicos que esta tableta puede capturar ahora."""
        self.env["sng.inventario.dispositivo"]._app_dispositivo(dispositivo)
        counts = self.sudo().search(self._app_dominio(), order="count_date, id")
        return [c._app_resumen() for c in counts]

    @api.model
    def app_ciclico_catalogo(self, count_id, dispositivo):
        """Productos del conteo para contar sin conexión. ``qty`` es lo ya
        contado (por cualquier tableta o en Odoo); nunca el teórico."""
        count, _tableta = self._app_ciclico(count_id, dispositivo)
        lineas = []
        for line in count._app_lineas():
            producto = line.product_id
            contada = line.state in ("counted", "adjusted")
            reconteo = line.state == "pending" and line.review_state == "recount"
            lineas.append({
                "id": line.id,
                "product_id": producto.id,
                "nombre": producto.name or "",
                "referencia": producto.default_code or "",
                "barcode": producto.barcode or "",
                "uom": line.product_uom_id.name or "",
                "location_id": line.location_id.id,
                "ubicacion": line.location_id.complete_name or "",
                "lote": line.lot_id.name or "",
                "estado": "contado" if contada else "pendiente",
                "qty": line.counted_qty if contada else None,
                "reconteo": reconteo,
                "motivo": (line.review_reason or "") if reconteo else "",
            })
        return {"ciclico": count._app_resumen(), "lineas": lineas}

    @api.model
    def app_ciclico_registrar(self, count_id, capturas, dispositivo):
        """Registra el total contado de cada línea.

        ``capturas``: ``[{uuid, line_id, qty, fecha}]``. Devuelve
        ``{aceptadas: [uuid], rechazadas: [{uuid, motivo}], ciclico}``.
        Idempotente por uuid; una captura rechazada no tumba el lote."""
        count, tableta = self._app_ciclico(count_id, dispositivo)
        Capture = self.env["sng.cycle.count.capture"].sudo()
        uuids = [str((c or {}).get("uuid") or "").strip() for c in capturas]
        ya_guardadas = set(Capture.search([("sng_uuid", "in", [u for u in uuids if u])]).mapped("sng_uuid"))
        aceptadas, rechazadas = [], []

        motivo_general = False
        if count.state not in ESTADOS_CAPTURA:
            motivo_general = _("El conteo %s ya no está recibiendo cantidades.", count.name)
        elif count.state == "draft" and any(u and u not in ya_guardadas for u in uuids):
            try:
                with self.env.cr.savepoint():
                    count.action_start()
            except (UserError, ValidationError, AccessError) as error:
                motivo_general = str(error.args[0] if error.args else error)

        lineas = count.line_ids
        for item, uuid in zip(capturas, uuids):
            if not uuid:
                rechazadas.append({"uuid": "", "motivo": _("Captura sin identificador.")})
                continue
            if uuid in ya_guardadas:
                aceptadas.append(uuid)
                continue
            if motivo_general:
                rechazadas.append({"uuid": uuid, "motivo": motivo_general})
                continue
            motivo = self._app_validar_captura(item, lineas)
            if motivo:
                rechazadas.append({"uuid": uuid, "motivo": motivo})
                continue
            line = lineas.browse(int(item["line_id"]))
            try:
                with self.env.cr.savepoint():
                    line.with_context(_sng_cycle_app_captura=(tableta, uuid)).write(
                        {"counted_qty": float(item["qty"])})
            except (UserError, ValidationError, AccessError) as error:
                rechazadas.append({"uuid": uuid, "motivo": str(error.args[0] if error.args else error)})
                continue
            ya_guardadas.add(uuid)
            aceptadas.append(uuid)
        return {"aceptadas": aceptadas, "rechazadas": rechazadas, "ciclico": count._app_resumen()}

    @api.model
    def _app_validar_captura(self, item, lineas):
        try:
            line_id = int(item.get("line_id") or 0)
            qty = float(item.get("qty"))
        except (TypeError, ValueError, AttributeError):
            return _("Datos de la captura inválidos.")
        line = lineas.filtered(lambda l: l.id == line_id)
        if not line:
            return _("Ese producto no pertenece a este conteo.")
        if line.state in ("adjusted", "cancelled"):
            return _("%s ya no admite cambios.", line.product_id.display_name)
        if float_compare(qty, 0.0, precision_digits=6) < 0:
            return _("La cantidad contada no puede ser negativa.")
        return False

    @api.model
    def app_ciclico_terminar(self, count_id, dispositivo):
        """La tableta terminó: con todo contado, el conteo pasa a revisión de
        Jefatura. Si otra tableta ya lo envió, no hace nada."""
        count, tableta = self._app_ciclico(count_id, dispositivo)
        if count.state == "pending_review":
            return count._app_resumen()
        if count.state not in ESTADOS_CAPTURA:
            raise UserError(_("El conteo %s ya no está recibiendo cantidades.", count.name))
        pendientes = count._app_lineas().filtered(lambda l: l.state == "pending")
        if pendientes:
            raise UserError(_("Faltan %(n)s productos por contar en %(c)s.", n=len(pendientes), c=count.name))
        count.action_submit_for_approval()
        count.message_post(body=_("La tableta «%(t)s» terminó el conteo y lo envió a revisión de Jefatura.",
                                  t=tableta.name))
        return count._app_resumen()
