/** @odoo-module **/

import { Component, onMounted, onWillUnmount, onWillStart, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { mountStockView } from "./stock_view";

class StockView extends Component {
    static template = "analytics_sales_gerente_ventas.StockView";
    static props = {
        report: Object,
        preferences: Object,
        syncing: Boolean,
        onUpdate: Function,
        onSales: Function,
    };

    setup() {
        const root = useRef("view");
        const orm = useService("orm");
        const fetchCard = code => orm.call("analytics.sales.stock.report", "get_product_sheet", [code]);
        let dispose;
        onMounted(() => {
            dispose = mountStockView(root.el, this.props.report, this.props.preferences, fetchCard);
        });
        onWillUnmount(() => {
            if (dispose) dispose();
        });
    }

    get profileName() {
        const names = {
            administrador: "Administrador", gerente_ventas: "Gerente de ventas",
            supervisor: "Supervisor", tienda: "Tienda",
        };
        return names[this.props.report.role] || "";
    }

    get canSyncStock() {
        return ["administrador", "gerente_ventas"].includes(this.props.report.role);
    }
}

class StockAnalysis extends Component {
    static template = "analytics_sales_gerente_ventas.StockAnalysis";
    static components = { StockView };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.state = useState({ error: "", revision: 0, syncing: false, loading: false });
        this.preferences = {};
        this.report = null;
        onWillStart(() => this.refresh());
    }

    async refresh() {
        if (this.state.loading) return false;
        this.state.loading = true;
        try {
            const report = await this.orm.call("analytics.sales.stock.report", "get_stock_dashboard", []);
            if (this.report?.company_id !== report.company_id || this.report?.role !== report.role) {
                this.preferences = {};
            }
            this.report = report;
            this.state.error = "";
            this.state.revision++;
            return true;
        } catch (error) {
            this.report = null;
            this.preferences = {};
            this.state.error = error.data?.message || error.message || "No se pudo consultar el stock.";
            return false;
        } finally {
            this.state.loading = false;
        }
    }

    async onUpdate() {
        if (this.state.syncing || this.state.loading) return;
        this.state.syncing = true;
        try {
            // Los perfiles de consulta solo vuelven a leer su instantánea autorizada.
            if (!["administrador", "gerente_ventas"].includes(this.report?.role)) {
                await this.refresh();
                return;
            }
            const result = await this.orm.call("analytics.sales.sync", "action_sync_stock_now", []);
            if (result.error) {
                this.notification.add(result.error, { title: "Actualización de stock", type: "danger", sticky: true });
            } else if (await this.refresh()) {
                this.notification.add("Stock actualizado desde getstockmov.", { type: "success" });
            }
        } catch (error) {
            this.notification.add(error.data?.message || error.message || "Falló la actualización de stock.",
                { title: "Análisis de stock", type: "danger", sticky: true });
            await this.refresh();
        } finally {
            this.state.syncing = false;
        }
    }

    goSales() {
        return this.action.doAction("analytics_sales.action_analytics_sales_dashboard");
    }
}

registry.category("actions").add("analytics_sales_gerente_ventas.StockAnalysis", StockAnalysis);
