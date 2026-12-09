# -*- coding: utf-8 -*-
"""Permission-isolated target of the Odoo server action that opens Solicitud de plan.

The server action checks *write* ACL on ir.actions.server.model_id BEFORE running
its Python code, even when the action only opens a window.  We cannot tie
that action to loan.request because Contabilidad is strictly read-only there.

This transient model stores no loans and is never used for CRUD operations.
Its write ACL merely allows internal users to *navigate* using the menu;
loan.request keeps the original ACLs and record rules unchanged.
"""
from odoo import models


class LoanRequestMenuBridge(models.TransientModel):
    _name = 'loan.request.menu.bridge'
    _description = 'Accion de navegacion de solicitudes de plan'
