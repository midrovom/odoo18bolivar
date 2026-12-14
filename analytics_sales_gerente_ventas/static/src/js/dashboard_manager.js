/** @odoo-module **/
import { registry } from '@web/core/registry';
import { patch } from '@web/core/utils/patch';

const Dashboard = registry.category('actions').get('analytics_sales.Dashboard');

patch(Dashboard.prototype, {
    async onSync() {
        if (this.isAdmin) return super.onSync();
        if (!this.hasData || this.state.syncing ||
            !['tienda', 'supervisor', 'gerente_ventas'].includes(this.state.data.role)) return;
        this.state.syncing = true;
        try {
            const result = await this.orm.call('analytics.sales.sync', 'action_sync_now', []);
            if (result.ok === false) {
                this.notification.add('Algunas fuentes no se actualizaron. Consulte con el administrador.',
                    {title: 'Actualización con errores', type: 'warning', sticky: true});
            } else {
                this.notification.add('Información actualizada.',
                    {title: 'Actualización', type: 'success'});
            }
            // La consulta posterior conserva los filtros y el alcance
            // de locales que el servidor autoriza para este perfil.
            await this.loadData();
        } catch (error) {
            this.notification.add((error.data && error.data.message) || error.message ||
                'No se pudo actualizar la información.',
                {title: 'Error de actualización', type: 'danger', sticky: true});
        } finally {
            this.state.syncing = false;
        }
    },
    get isSalesManager() {
        return this.hasData && this.state.data.role === 'gerente_ventas';
    },
    get canSeeProfit() {
        return this.isAdmin || this.isSalesManager;
    },
    get profileLabel() {
        return this.isSalesManager ? 'GERENTE DE VENTAS' : super.profileLabel;
    },
    get title() {
        return this.isSalesManager ? 'Panel de rentabilidad' : super.title;
    },
    get subtitle() {
        return this.isSalesManager
            ? 'Ventas, devoluciones, costos y margen bruto de los locales asignados, en modo consulta.'
            : super.subtitle;
    },
    get cards() {
        const cards = super.cards;
        if (this.isSalesManager) {
            const m = this.state.data.metrics;
            cards.push(
                {key: 'profit', label: 'Utilidad bruta', val: this.money(m.profit), detail: 'Ventas netas − costo neto', accent: 'amber'},
                {key: 'margin', label: 'Margen bruto', val: this.pct(m.margin), detail: 'Utilidad / ventas netas', accent: 'mint'},
                {key: 'cost', label: 'Costo neto', val: this.money(m.cost), detail: 'Locales asignados', accent: 'violet'},
            );
        }
        return cards;
    },
    get hasCompleteCosts() {
        return this.canSeeProfit && Boolean(this.state.data.metrics.cost_complete);
    },
    get storeTable() {
        return this.isSalesManager ? this.top('stores', 9, 'profit') : super.storeTable;
    },
    rows(dim) {
        if (!this.isSalesManager) return super.rows(dim);
        if (!this.hasData) return [];
        const source = (this.state.data.rankings || {})[dim] || [];
        const key = this.state.sort;
        return [...source].sort((a, b) => (b[key] ?? -Infinity) - (a[key] ?? -Infinity) || b.sales - a.sales)
            .slice(0, dim === 'products' ? 12 : 10);
    },
    async loadData() {
        const initialSort = this.state.sort;
        await super.loadData();
        if (this.isSalesManager && initialSort === 'profit') this.state.sort = 'profit';
    },
    get decisions() {
        const items = super.decisions;
        if (this.isSalesManager && this.hasCompleteCosts) {
            const best = this.top('stores', 1, 'profit')[0];
            if (best) {
                const fallback = items.findIndex(x => x.label === 'Calidad de facturación');
                if (fallback >= 0) items.splice(fallback, 1);
                items.push({kind: 'good', label: 'Utilidad del local', title: best.name,
                    detail: `${this.money(best.profit)} de utilidad bruta en el filtro actual.`});
            }
        }
        return items;
    },
    onExport() {
        if (!this.isSalesManager) return super.onExport();
        if (!this.hasData) return;
        const heads = ['Grupo', 'Nombre', 'Documentos FA', 'Unidades FA', 'Unidades DE',
            'Unidades netas', 'Facturado FA', 'Devoluciones DE', 'Venta neta',
            'Ticket FA', 'Unidades por documento', 'Costo neto', 'Utilidad', 'Margen %'];
        const output = [heads];
        for (const kind of ['stores', 'lines', 'brands', 'sellers', 'products', 'sale_types']) {
            for (const item of (this.state.data.rankings[kind] || [])) {
                output.push([kind, item.name, item.invoices, item.fa_units, item.de_units, item.units,
                    item.fa_sales, item.de_sales, item.sales, item.ticket, item.units_per_invoice,
                    item.cost, item.profit, item.margin]);
            }
        }
        const csv = '\ufeff' + output.map(row => row.map(x => `"${String(x ?? '').replace(/"/g, '""')}"`).join(';')).join('\r\n');
        const url = URL.createObjectURL(new Blob([csv], {type: 'text/csv;charset=utf-8'}));
        const a = document.createElement('a');
        a.href = url;
        a.download = 'Analytics_Sales_Gerente_' + new Date().toISOString().slice(0, 10) + '.csv';
        a.click();
        URL.revokeObjectURL(url);
    },
});
