from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    views = env["ir.ui.view"].with_context(active_test=False, no_cow=True)
    for xmlid in ("callphone_layout_options", "callphone_footer_options"):
        generic = env.ref("website_callphone_snippets." + xmlid, raise_if_not_found=False)
        if not generic or not generic.key:
            continue
        copies = views.search([("key", "=", generic.key), ("website_id", "!=", False)])
        if copies:
            copies.write({"arch_db": generic.arch_db, "active": True, "priority": generic.priority})
