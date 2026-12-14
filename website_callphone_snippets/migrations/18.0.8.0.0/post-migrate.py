from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    generic = env.ref("website_callphone_snippets.template_header_callphone", raise_if_not_found=False)
    if not generic:
        return
    views = env["ir.ui.view"].with_context(active_test=False, no_cow=True)
    copies = views.search([("key", "=", generic.key), ("website_id", "!=", False)])
    for view in copies:
        if "cp-notify-toggle" in (view.arch_db or ""):
            view.write({"arch_db": generic.arch_db})
