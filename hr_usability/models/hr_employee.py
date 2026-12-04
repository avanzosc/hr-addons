# Copyright 2026 Alfredo - AvanzOSC
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
from odoo import api, models
from odoo.osv import expression


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    @api.model
    def _search_display_name(self, operator, value):
        domain = super()._search_display_name(operator, value)
        if not value or not isinstance(value, str):
            return domain
        barcode_domain = [("barcode", operator, value)]
        if operator in expression.NEGATIVE_TERM_OPERATORS:
            return expression.AND([domain, barcode_domain])
        return expression.OR([domain, barcode_domain])
