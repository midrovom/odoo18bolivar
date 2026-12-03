import logging

from odoo import _, SUPERUSER_ID
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_is_zero

_logger = logging.getLogger(__name__)


def _nonzero(quant, field):
    return not float_is_zero(quant[field], precision_rounding=quant.product_uom_id.rounding)


def post_init_hook(env):
    """One-time, native inventory adjustment. Never updates other warehouses."""
    warehouses = env['stock.warehouse'].with_user(SUPERUSER_ID).with_context(active_test=False)
    warehouse = warehouses.search([('code', '=', 'XAD')])
    # Installation runs in a system environment, not necessarily the UI company.
    # Never guess which company to use when XAD exists more than once.
    if len(warehouse) != 1 or not warehouse.view_location_id or not warehouse.lot_stock_id:
        raise UserError(_('Debe existir un único almacén con código XAD en toda la base de datos. No se realizó ningún ajuste.'))
    company = warehouse.company_id
    ctx = {'allowed_company_ids': [company.id], 'active_test': False}
    Location = env['stock.location'].with_user(SUPERUSER_ID).with_context(ctx)
    root = warehouse.view_location_id
    domain = [('id', 'child_of', root.id), ('usage', '=', 'internal'),
              ('company_id', '=', company.id)]
    # Do not enter another warehouse subtree, even if the hierarchy is unusual.
    other_roots = warehouses.search([('id', '!=', warehouse.id)]).view_location_id
    nested = other_roots.filtered(lambda loc: root.id in [int(x) for x in (loc.parent_path or '').split('/') if x])
    if nested:
        domain.append(('id', 'not in', Location.search([('id', 'child_of', nested.ids)]).ids))
    locations = Location.search(domain)
    if warehouse.lot_stock_id not in locations or locations.filtered(lambda loc: loc.warehouse_id != warehouse):
        raise UserError(_('La estructura de ubicaciones de XAD no es segura. No se realizó ningún ajuste.'))
    Quant = env['stock.quant'].with_user(SUPERUSER_ID).with_context(ctx)
    quant_domain = [('company_id', '=', company.id), ('location_id', 'in', locations.ids),
                    ('location_id.usage', '=', 'internal')]
    quants = Quant.search(quant_domain, order='id')
    # Protect the whole stock variant in XAD, not only the affected quant.
    reserved = quants.filtered(lambda q: q.reserved_quantity != 0.0)
    pending = quants.filtered('inventory_quantity_set')
    protected_ids = set((reserved | pending).product_id.ids)
    targets = quants.filtered(lambda q: q.product_id.id not in protected_ids
                              and _nonzero(q, 'quantity'))
    skipped = quants.filtered(lambda q: q.product_id.id in protected_ids)
    _logger.info(
        'XAD: productos omitidos=%s, quants omitidos=%s, reservas=%s, conteos pendientes=%s',
        len(protected_ids), len(skipped), len(reserved), len(pending))
    for product in skipped.product_id:
        _logger.info('XAD: producto omitido ID=%s, referencia=%s',
                     product.id, product.default_code or '')
    # Native inventory counterparty must be virtual, not a physical warehouse.
    for product in targets.product_id.with_company(company):
        counterpart = product.property_stock_inventory
        if not counterpart or counterpart.usage != 'inventory' or (counterpart.company_id and counterpart.company_id != company):
            raise UserError(_('Ubicación de ajuste inválida para %s. No se realizó ningún ajuste.') % product.display_name)
    count, products = len(targets), len(targets.product_id)
    # Never clear pending counts, unreserve stock or write to protected products.
    if targets:
        targets.with_context(inventory_mode=True).write({'inventory_quantity_auto_apply': 0.0})
    env.flush_all()
    env.invalidate_all()
    # Verify only eligible products; skipped products may legitimately retain stock.
    remaining = Quant.search(quant_domain).filtered(
        lambda q: q.product_id.id not in protected_ids and _nonzero(q, 'quantity'))
    if remaining:
        raise UserError(_('La comprobación final de los productos elegibles de XAD no quedó en cero. Se revierte el ajuste.'))
    # No manual commits: the installation transaction owns rollback/commit.
    _logger.info(
        'XAD: ajuste automático finalizado. Empresa=%s, almacén=%s, productos ajustados=%s, quants ajustados=%s, productos omitidos=%s',
        company.id, warehouse.id, products, count, len(protected_ids))
