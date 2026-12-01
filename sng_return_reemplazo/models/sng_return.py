# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class SngReturn(models.Model):
    _inherit = "sng.return"

    replaces_id = fields.Many2one(
        "sng.return",
        string="Reemplaza a",
        copy=False,
        index=True,
        domain="[('partner_id', '=', partner_id), ('state', '=', 'cancelled'), ('id', '!=', id)]",
        help="Devolución cancelada que esta sustituye. Al confirmar, las entradas a bodega "
             "registradas con el número anterior pasan a este número.",
    )
    replaced_by_ids = fields.One2many(
        "sng.return",
        "replaces_id",
        string="Reemplazada por",
        readonly=True,
    )
    picking_ids = fields.Many2many(
        "stock.picking",
        string="Entradas a bodega",
        compute="_compute_picking_ids",
    )
    picking_count = fields.Integer(
        string="Cant. entradas",
        compute="_compute_picking_ids",
    )

    def _compute_picking_ids(self):
        for record in self:
            pickings = self.env["stock.picking"]
            if record.name and record.name != _("Nuevo"):
                pickings = pickings.search([("origin", "=", record.name)])
            record.picking_ids = pickings
            record.picking_count = len(pickings)

    @api.constrains("replaces_id", "partner_id")
    def _check_replaces_id(self):
        for record in self.filtered("replaces_id"):
            replaced = record.replaces_id
            if replaced == record:
                raise ValidationError(_("Una devolución no puede reemplazarse a sí misma."))
            if replaced.partner_id.commercial_partner_id != record.partner_id.commercial_partner_id:
                raise ValidationError(_(
                    "La devolución %(old)s es de otro cliente. Solo se puede reemplazar una "
                    "devolución del mismo cliente.", old=replaced.name))

    def _take_over_replaced_pickings(self):
        """Pasa a esta devolución las entradas a bodega de la devolución que reemplaza.

        La clave de idempotencia de la entrada no se toca, para que un reenvío de la app
        de ruteros siga encontrando la entrada existente en vez de duplicarla.
        """
        for record in self.filtered(lambda r: r.replaces_id and r.state == "confirmed"):
            replaced = record.replaces_id
            if replaced.state != "cancelled":
                raise UserError(_(
                    "Para reemplazar la devolución %(old)s primero debe cancelarla.", old=replaced.name))
            pickings = self.env["stock.picking"].sudo().search([
                ("origin", "=", replaced.name),
                ("company_id", "=", record.company_id.id),
            ])
            if not pickings:
                continue
            pickings.write({"origin": record.name})
            for picking in pickings:
                picking.message_post(body=_(
                    "Documento de origen cambiado de %(old)s a %(new)s: la devolución %(old)s "
                    "se canceló y %(new)s la reemplaza.", old=replaced.name, new=record.name))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._take_over_replaced_pickings()
        return records

    def write(self, vals):
        res = super().write(vals)
        if "state" in vals or "replaces_id" in vals:
            self._take_over_replaced_pickings()
        return res

    def action_set_to_draft(self):
        self._check_supervisor_access()
        for record in self:
            vigentes = record.replaced_by_ids.filtered(lambda r: r.state != "cancelled")
            if vigentes:
                raise UserError(_(
                    "La devolución %(old)s ya fue reemplazada por %(new)s y no se puede reactivar.",
                    old=record.name, new=", ".join(vigentes.mapped("name"))))
        return super().action_set_to_draft()

    def action_view_pickings(self):
        self.ensure_one()
        return {
            "name": _("Entradas a bodega"),
            "type": "ir.actions.act_window",
            "res_model": "stock.picking",
            "view_mode": "list,form",
            "domain": [("id", "in", self.picking_ids.ids)],
            "context": {"create": False},
        }
