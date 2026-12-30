/** @odoo-module **/
import { registry } from '@web/core/registry';
import { patch } from '@web/core/utils/patch';

const Dashboard = registry.category('actions').get('analytics_sales.Dashboard');
patch(Dashboard.prototype, {
    get canSeeStock() {
        return this.hasData && ['administrador', 'gerente_ventas', 'supervisor', 'tienda'].includes(this.state.data.role);
    },
    onOpenStockAnalysis() {
        if (!this.canSeeStock) return;
        return this.action.doAction('analytics_sales_gerente_ventas.action_analytics_sales_stock_analysis');
    },
});
