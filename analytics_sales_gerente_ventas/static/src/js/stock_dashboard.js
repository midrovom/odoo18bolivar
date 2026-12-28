/** @odoo-module **/
import { Component, onWillStart, useState } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';

const COLORS = ['#bda3f7','#60d5cb','#ffbd82','#ff879c','#7fa9fa','#f5d48e','#af9fd5','#63bfc4'];
const nf = new Intl.NumberFormat('es-EC', {maximumFractionDigits: 2});

class StockAnalysis extends Component {
    static template = 'analytics_sales_gerente_ventas.StockAnalysis';
    setup() {
        this.orm = useService('orm');
        this.action = useService('action');
        this.notification = useService('notification');
        this.state = useState({
            loading:true, busy:false, syncing:false, loadingMore:false, exporting:false,
            error:'', rows:[], total:0, has_more:false, options:{warehouse:[],line:[],brand:[],supplier:[]},
            metrics:{products:0,stock:0,frequency:0,income:0,missing_income:0,days:0,old:0}, brands:[], aging:[],
            role:'', company:'', logo_url:'', updated_at:'', recent_movements:[], last_movement_date:'', missing_dates:0,
            filters:{search:'',warehouse:'',line:'',brand:'',supplier:''},
        });
        this.requestNo = 0;
        onWillStart(() => this.refresh());
    }
    num(x) { return nf.format(Number(x) || 0); }
    percent(n, max) { return `${Math.max(0, Math.min(100, 100 * (Number(n) || 0) / Math.max(1, Number(max) || 0)))}%`; }
    get canSeeStock() { return ['administrador','gerente_ventas'].includes(this.state.role); }
    get isAdmin() { return this.state.role === 'administrador'; }
    get profileName() { return this.isAdmin ? 'ADMINISTRADOR' : 'GERENTE DE VENTAS'; }
    get topRows() { return this.state.rows.slice(0, 10); }
    get latestMovements() { return this.state.recent_movements || []; }
    get topFrequency() { return Math.max(1, ...this.topRows.map(row => row.frequency || 0)); }
    get ageMaximum() { return Math.max(1, ...this.state.aging.map(x => x.value || 0)); }
    get incomeBrands() {
        return [...this.state.brands].sort((a,b) => b.income - a.income).slice(0,10);
    }
    get incomeMaximum() { return Math.max(1, ...this.incomeBrands.map(b => b.income || 0)); }
    get donutBrands() {
        const base = this.state.brands.slice(0, 7);
        const others = this.state.brands.slice(7).reduce((n, b) => n + (Number(b.frequency) || 0), 0);
        return others ? [...base, {name:'OTRAS MARCAS', frequency:others}] : base;
    }
    get donutStyle() {
        const total = this.state.brands.reduce((a,b)=>a+(Number(b.frequency)||0),0);
        if (!total) return 'background: conic-gradient(#263049 0% 100%);';
        let start=0;
        const sections=[];
        for (const [i, item] of this.donutBrands.entries()) {
            const end = start + (Number(item.frequency)||0) / total * 100;
            sections.push(`${COLORS[i % COLORS.length]} ${start}% ${end}%`);
            start=end;
        }
        return `background: conic-gradient(${sections.join(',')});`;
    }
    brandColor(index) {return COLORS[index % COLORS.length];}
    ageColor(index) {return ['#73dfb0','#60d5cb','#ffbd82','#ff879c','#9ea9bf'][index % 5];}
    badge(days, date) {return !date ? 'Sin movimiento' : days >= 90 ? '90+ días' : days >= 61 ? '61–89 días' : '0–60 días';}
    statusClass(days, date) {return !date ? 'unknown' : days >= 90 ? 'old' : days >= 61 ? 'mid' : 'new';}
    prettyDate(date) {
        if (!date) return 'Sin movimiento registrado';
        const parts = String(date).split('-');
        return parts.length===3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : String(date);
    }
    movementTimelineWidth(date) {
        // La barra indica la posición temporal entre la fecha más antigua y
        // la más reciente de los ítems listados; la fecha exacta siempre se ve.
        const dates = this.latestMovements.map(r => Date.parse(`${r.movement_date}T00:00:00Z`));
        const valid = dates.filter(Number.isFinite);
        const current = Date.parse(`${date}T00:00:00Z`);
        if (!valid.length || !Number.isFinite(current)) return '0%';
        const min = Math.min(...valid), max = Math.max(...valid);
        return `${min === max ? 100 : (12 + 88 * (current - min) / (max - min)).toFixed(1)}%`;
    }
    async fetchPage(offset) {
        return this.orm.call('analytics.sales.stock.report','get_analysis',[
            {...this.state.filters},offset]);
    }
    async refresh() {
        const request = ++this.requestNo;
        this.state.busy = true;
        this.state.error = '';
        try {
            const data = await this.fetchPage(0);
            if (request !== this.requestNo) return;
            this.state.rows = data.rows || [];
            this.state.total = data.total || 0;
            this.state.has_more = Boolean(data.has_more);
            this.state.role = data.role || '';
            this.state.company = data.company || '';
            this.state.logo_url = data.logo_url || '';
            this.state.updated_at = data.updated_at || '';
            this.state.options = data.options || {warehouse:[],line:[],brand:[],supplier:[]};
            this.state.metrics = data.metrics || this.state.metrics;
            this.state.brands = data.brands || [];
            this.state.aging = data.aging || [];
            this.state.recent_movements = data.recent_movements || [];
            this.state.last_movement_date = data.last_movement_date || '';
            this.state.missing_dates = Number(data.missing_dates) || 0;
        } catch (err) {
            if (request !== this.requestNo) return;
            this.state.rows = [];
            this.state.total = 0;
            this.state.has_more = false;
            this.state.recent_movements = [];
            this.state.last_movement_date = '';
            this.state.missing_dates = 0;
            this.state.error = err.data?.message || err.message || 'No se pudo consultar el análisis de stock.';
        } finally {
            if (request === this.requestNo) {
                this.state.busy = false;
                this.state.loading = false;
            }
        }
    }
    async loadMore() {
        if (this.state.loadingMore || this.state.busy || !this.state.has_more) return;
        const request = this.requestNo;
        this.state.loadingMore = true;
        try {
            const data = await this.fetchPage(this.state.rows.length);
            if (request !== this.requestNo) return;
            this.state.rows = [...this.state.rows, ...(data.rows || [])];
            this.state.has_more = Boolean(data.has_more);
        } catch (err) {
            this.notification.add(err.data?.message || err.message || 'No se pudieron cargar más filas.',
                {type: 'warning'});
        } finally {
            this.state.loadingMore = false;
        }
    }
    onTableScroll(ev) {
        const el=ev.currentTarget;
        if (el.scrollTop+el.clientHeight >= el.scrollHeight-180) this.loadMore();
    }
    async onFilterChange(ev) {
        const field = ev.currentTarget.dataset.field;
        if (!Object.prototype.hasOwnProperty.call(this.state.filters, field)) return;
        this.state.filters[field] = ev.currentTarget.value;
        await this.refresh();
    }
    async clearFilters() {
        this.state.filters = {search:'',warehouse:'',line:'',brand:'',supplier:''};
        await this.refresh();
    }
    async onUpdate() {
        if (this.state.syncing) return;
        this.state.syncing=true;
        try {
            const result=await this.orm.call('analytics.sales.sync','action_sync_stock_now',[]);
            if (result.error) {
                this.notification.add(result.error,{title:'Actualización de stock',type:'danger',sticky:true});
            } else {
                this.notification.add('Stock actualizado desde getstockmov.',{title:'Análisis de stock',type:'success'});
                await this.refresh();
            }
        } catch(err) {
            this.notification.add(err.data?.message || err.message || 'Falló la actualización de stock.',
                {title:'Error en getstockmov',type:'danger',sticky:true});
        } finally {this.state.syncing=false;}
    }
    async onExport() {
        if (this.state.exporting) return;
        this.state.exporting=true;
        try {
            const cols=[['stock_qty','Stock'],['product_code','producto'],['product_name','nProducto'],
                ['warehouse_code','Bodega'],['warehouse_name','nBodega'],['line_name','nLinea'],
                ['brand','Marca'],['supplier','Proveedor'],['movement_date','Fecha'],
                ['days','Dias'],['income_qty','Ingresos'],['frequency','Frecuencia']];
            const escapeCsv = value => `"${String(value ?? '').replaceAll('"','""')}"`;
            const lines=[cols.map(pair=>escapeCsv(pair[1])).join(';')];
            let offset=0;
            for (;;) {
                const page = await this.fetchPage(offset);
                const rows=page.rows || [];
                for(const row of rows) lines.push(cols.map(([field])=>
                    escapeCsv(field === 'income_qty' && row.income_reported === false ? '' : row[field])
                ).join(';'));
                offset += rows.length;
                if (!page.has_more || !rows.length) break;
            }
            const blob=new Blob(['\ufeff'+lines.join('\r\n')],{type:'text/csv;charset=utf-8'});
            const url=URL.createObjectURL(blob);
            const a=document.createElement('a');
            a.href=url;a.download='Analisis_stock_'+new Date().toISOString().slice(0,10)+'.csv';
            document.body.appendChild(a);a.click();a.remove();
            setTimeout(()=>URL.revokeObjectURL(url),1000);
        } catch(err) {
            this.notification.add(err.data?.message || err.message || 'No se pudo exportar.', {type:'danger'});
        } finally {this.state.exporting=false;}
    }
    goSales() {return this.action.doAction('analytics_sales.action_analytics_sales_dashboard');}
}

registry.category('actions').add('analytics_sales_gerente_ventas.StockAnalysis',StockAnalysis);
