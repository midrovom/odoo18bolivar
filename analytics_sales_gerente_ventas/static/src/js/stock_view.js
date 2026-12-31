/** @odoo-module **/

// Una instancia por acción de Odoo. Los datos llegan filtrados por el servidor.
export function mountStockView(root, report, preferences, fetchCard) {
    const abort = new AbortController();
    const listen = (target, event, listener) => target.addEventListener(event, listener, {signal: abort.signal});
    const $ = id => root.querySelector('#as26-' + id);
    const roleLabel = {
        administrador: 'Administrador', gerente_ventas: 'Gerente de ventas',
        supervisor: 'Supervisor', tienda: 'Tienda',
    }[report.role] || '';
    const showSupplier = report.role !== 'supervisor' && report.show_supplier !== false;
    const filterKeys = showSupplier ? ['line', 'brand', 'supplier'] : ['line', 'brand'];
    const dimensions = showSupplier ? ['line','brand','pid','supplier'] : ['line','brand','pid'];
    const barsPerPage = 15;
    let rankPage = 0;
    const syncTime = report.updated_at ? new Date(report.updated_at.replace(' ', 'T') + 'Z') : null;
    const synchronized = syncTime && Number.isFinite(syncTime.valueOf());
    const syncLabel = synchronized
        ? 'Actualizado el ' + new Intl.DateTimeFormat('es-EC', {
            day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
        }).format(syncTime)
        : 'Sin fecha de sincronización';
    const fileDate = synchronized ? report.updated_at.slice(0,10) : new Date().toISOString().slice(0,10);
    const icons={
      sales:'<path d="M3 3h2l2.8 12h11.7l2.3-8.5H6M10 10l2 2 4-4"/><circle cx="10" cy="20" r="1"/><circle cx="18" cy="20" r="1"/>',
      cube:'<path d="m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5"/>',
      layers:'<path d="m12 2 10 5-10 5L2 7zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
      box:'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
      arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
      chevron:'<path d="m9 6 6 6-6 6"/>',prev:'<path d="m15 6-6 6 6 6"/>',
      in:'<path d="M12 2v12m-5-5 5 5 5-5M3 14v5a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-5"/>',
      flow:'<path d="M3 7h17l-4.5-4.5M21 17H4l4.5 4.5"/>',
      calendar:'<rect x="3" y="5" width="18" height="16" rx="2.5"/><path d="M7 3v4m10-4v4M3 10.5h18"/>',
      wh:'<path d="M3 21V8l9-5 9 5v13H3Zm4 0V11h10v10M7 14h10M7 17h10"/>',
      filter:'<path d="M3 7h4m4 0h10M3 17h10m4 0h4"/><circle cx="9" cy="7" r="2.5"/><circle cx="15" cy="17" r="2.5"/>',
      print:'<path d="M6 9V3h12v6M6 17H3V9h18v8h-3m-12-3h12v7H6zM17 11.5h1"/>',
      info:'<circle cx="12" cy="12" r="9.5"/><path d="M12 11v5.5m0-9v.1"/>',
      guide:'<path d="M12 6c-3-2-6.5-2-10-1v14c3.5-1 7-1 10 1 3-2 6.5-2 10-1V5c-3.5-1-7-1-10 1Zm0 0v14"/>',
      close:'<path d="M5 5l14 14M19 5 5 19"/>',
      clock:'<circle cx="12" cy="12" r="9.5"/><path d="M12 6v6l4 2"/>',
      alert:'<path d="M10.4 4.2a1.9 1.9 0 0 1 3.2 0l8 14a1.8 1.8 0 0 1-1.6 2.6H4a1.8 1.8 0 0 1-1.6-2.6zM12 9v4.5m0 3v.1"/>',
      search:'<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
      up:'<path d="M12 20V4m-6 6 6-6 6 6"/>',down:'<path d="M12 4v16m-6-6 6 6 6-6"/>',
      sort:'<path d="M8 19V5L4 9m12-4v14l4-4"/>',
      cross:'<path d="M5 4h14v16H5zM9 2v4m6-4v4M8 11h8m-8 4h5"/>',
      pause:'<circle cx="12" cy="12" r="9"/><path d="M9.5 8.5v7m5-7v7"/>'
    };
    const ic=(i,s=18)=>'<svg aria-hidden="true" width="'+s+'" height="'+s+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+icons[i]+'</svg>';
    const e=x=>String(x??'').replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]));
    const norm=x=>String(x).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/\s+/g,' ').trim();
    const locale=new Intl.Collator('es',{sensitivity:'base',numeric:true}).compare;
    const nf=new Intl.NumberFormat('de-DE',{maximumFractionDigits:2}), pf=new Intl.NumberFormat('de-DE',{minimumFractionDigits:1,maximumFractionDigits:1});
    const n=x=>x==null?'—':nf.format(x), perc=(x,t)=>x!=null&&t>0&&x>=0?(x>0&&100*x/t<.05?'&lt;0,1':pf.format(100*x/t))+' %':'—', ratio=(x,t)=>t>0?Math.min(100,Math.max(0,100*x/t)):0;
    // El ERP entrega dólares. Los acumulados de ventas se mantienen en centavos.
    const dollarFormat=new Intl.NumberFormat('de-DE',{minimumFractionDigits:2,maximumFractionDigits:2});
    const usd=cents=>cents==null?'—':(cents<0?'−':'')+'$\u00a0'+dollarFormat.format(Math.abs(cents)/100);
    const plural=(qty,s,m=s+'s')=>n(qty)+' '+(qty===1?s:m);
    const date=iso=>iso?iso.split('-').reverse().join('/'):'—';
    const roundQty=value=>Math.round(value*100)/100;
    const lines={'TELEFONOS':'Teléfonos','ACCESORIOS DE TELEFONOS':'Accesorios de teléfonos','ACCESORIOS DE COMPUTACION':'Accesorios de computación','REPUESTOS PARA TELEFONOS Y TABLETS':'Repuestos para teléfonos y tablets','PRODUCTOS EN PROMOCION':'Productos en promoción','PERIFERICOS':'Periféricos','LINEA BLANCA':'Línea blanca','SEGURIDAD ELECTRONICA':'Seguridad electrónica','PARTES Y PIEZAS DE COMPUTACION':'Partes y piezas de computación','EQUIPOS PORTATILES':'Equipos portátiles','ACCESORIOS PARA PORTATILES Y TABLETAS':'Accesorios para portátiles y tabletas'};
    const lineName=x=>Object.prototype.hasOwnProperty.call(lines,x)?lines[x]:x.charAt(0)+x.slice(1).toLowerCase();

    // Un código puede llevar distinta información descriptiva según la bodega.
    // El consolidado agrupa por código y la fila detallada conserva la descripción de origen.
    const ids = new Map();
    const products = report.catalog.map(([code,name,line,brand,sourceSupplier]) => {
        const supplier=showSupplier ? sourceSupplier : undefined;
        if (!ids.has(code)) ids.set(code, ids.size);
        return {pid:ids.get(code),code,name,line,brand,supplier,text:norm([code,name,line,brand,supplier].join(' '))};
    });
    const places = report.warehouses.map(([key,raw],wid)=>({key,raw,wid,wh:raw}));
    const rows = report.rows.map(([p,w,stock,entries,mov,iso,elapsed,salesAmount],id)=>{
        const days = iso && elapsed != null ? elapsed : null;
        return {
            ...products[p], ...places[w], stock, mov, days, date:iso || null, id,
            income:entries == null ? null : Math.round(entries*100),
            sales:salesAmount == null ? null : Math.round(salesAmount*100),
            band:days==null?3:days<90?0:days<=365?1:2,
            old:days!=null&&days>=90?stock:0, aged:days>365?stock:0, idle:stock>0&&mov===0?stock:0
        };
    });
    const isIncident = w => /\b(robos?|hurtos?|incidencias?)\b/.test(norm(w.wh));
    function group(list,dim){
     const m=new Map();
     for(const r of list){
       const k=dim?r[dim]:0;
       if(!m.has(k))m.set(k,{...(dim==='wid'?places[k]:dim==='pid'?{pid:k,code:r.code,name:r.name,line:r.line,brand:r.brand,supplier:r.supplier}:{}),k,stock:0,mov:0,income:null,sales:null,old:0,aged:0,idle:0,days:null,date:null,parts:[0,0,0,0],items:[]});
       const g=m.get(k);
       g.stock+=r.stock;g.old+=r.old;g.aged+=r.aged;g.mov+=r.mov;g.idle+=r.idle;
       if(r.sales!=null)g.sales=(g.sales??0)+r.sales;
       if(r.income!=null)g.income=(g.income??0)+r.income;
       if(r.date && (!g.date || r.date>g.date)){g.date=r.date;g.days=r.days}
       g.parts[r.band]+=r.stock;g.items.push(r);
     }
     for(const g of m.values()){
        g.count=g.items.length;
        for(const key of ['stock','old','aged','idle'])g[key]=roundQty(g[key]);
        g.parts=g.parts.map(roundQty);
     }
     return m
    }
    const order=(arr,k,dir=-1)=>[...arr].sort((a,b)=>a[k]==null&&b[k]==null?0:a[k]==null?1:b[k]==null?-1:dir*(typeof a[k]==='number'?a[k]-b[k]:locale(a[k],b[k]))||locale(a.code||a.key||a.k,b.code||b.key||b.k));
    const empty=()=>({wh:[],line:'',brand:'',...(showSupplier?{supplier:''}:{}),q:''});
    let filters=empty(),tab='home',visible,T,P,W,whList,prodList,I,stats,modal,groups,tableRows;
    let mode='pid',band='all',segment='all',dim='line',measure='aged',whMeasure='stock',sortKey='stock',direction=-1,page=0;
    const pages={home:['Resumen','Análisis de inventario'],wh:['Bodegas','Distribución por bodega'],prod:['Productos','Análisis de inventario por producto'],idle:['Sin movimientos','Stock sin movimientos']};
    const bands=['Menos de 90 días','90 a 365 días','Más de 365 días','Sin fecha'];
    const names={line:'Línea',brand:'Marca',supplier:'Proveedor',pid:'Producto',wid:'Bodega',stock:'Stock',aged:'Más de 365 días',old:'90 días o más',mov:'Movimientos',income:'Entradas',sales:'Ventas (USD)',idle:'Frecuencia cero'};
    const crit={'all':'Todas las fechas','old':'90 días o más',0:'Menos de 90 días',1:'90 a 365 días',2:'Más de 365 días',3:'Sin fecha'};
    function filterRows(f){
     const tokens=norm(f.q).split(' ').filter(Boolean), wh=new Set(f.wh);
     return rows.filter(r=>(!wh.size||wh.has(r.wid))&&filterKeys.every(k=>!f[k]||f[k]===r[k])&&tokens.every(t=>r.text.includes(t)))
    }
    function calculate(){
     visible=filterRows(filters);T=group(visible).get(0);
     P=group(visible,'pid');W=group(visible,'wid');
     whList=order(W.values(),'stock');prodList=order(P.values(),'stock');
     I=visible.filter(r=>r.idle).map(r=>{
        const others=P.get(r.pid).items.filter(x=>x.mov>0).sort((a,b)=>b.mov-a.mov||(b.date||'').localeCompare(a.date||'')||locale(a.wh,b.wh));
        const ref=others[0],recent=others.some(x=>x.days!=null&&x.days<90);
        return {...r,ref,others,recent,other:ref?.wh,otherMov:ref?.mov,otherDays:ref?.date};
     });
     stats={};
     for(const [key,list] of Object.entries({all:I,yes:I.filter(r=>r.ref),recent:I.filter(r=>r.recent),past:I.filter(r=>r.ref&&!r.recent),no:I.filter(r=>!r.ref)}))
        stats[key]={list,qty:list.reduce((a,x)=>a+x.stock,0),sku:new Set(list.map(x=>x.pid)).size};
    }
    const link=(act,label,extra='',cls='textlink')=>`<button type="button" class="${cls}" data-act="${act}" ${extra}>${label}</button>`;
    const emptyView=(title,sub='')=>`<div class="empty">${ic('search',26)}<h3>${title}</h3><p>${sub}</p></div>`;
    const dot=i=>`<i class="dot c${i}"></i>`;
    const cap=(t,s='',extra='')=>`<div class="cap"><div><h2>${t}</h2>${s?'<p>'+s+'</p>':''}</div>${extra}</div>`;
    function kpis(){
     const set=[
      ['cube','Stock neto',n(T?.stock??0),true],
      ['box','Productos únicos',n(P.size)],
      ['in','Entradas',n(T?.income==null?null:T.income/100),true],
      ['flow','Movimientos',n(T?.mov??0)],
      ['sales','Ventas (USD)',usd(T?.sales)],
     ];
     return set.map(([icon,label,value,quantity],i)=>`<div class="metric m${i}"><div class="metric-icon">${ic(icon,23)}</div><div><span>${label}${quantity?'<em> (uds.)</em>':''}</span><div class="metricval">${value}${quantity?'<small> uds.</small>':''}</div></div></div>`).join('')
    }
    function context(){
     return ic('calendar',16)+'<span>'+e(syncLabel)+'</span><i></i><span>'+plural(W.size,'bodega')+'</span><i></i><span>'+plural(visible.length,'registro')+'</span><i class="roleSep"></i><span class="viewtag">'+e(roleLabel)+'</span>';
    }
    const shownFilter=(k)=>k==='wh'?(filters.wh.length<=3?filters.wh.map(id=>places[id].key).join(', '):plural(filters.wh.length,'bodega')):k==='line'?lineName(filters[k]):filters[k];
    function remember(){
     Object.assign(preferences,{tab,mode,band,segment,dim,measure,whMeasure,sortKey,direction,page,rankPage,lineMetric,allLines,
       filters:{...filters,wh:filters.wh.map(id=>places[id].key)}});
    }
    function restore(){
     const saved=preferences.filters;
     if(!saved)return;
     filters.q=saved.q;
     filters.wh=places.filter(w=>saved.wh.includes(w.key)).map(w=>w.wid);
     for(const k of filterKeys)if(options[k].includes(saved[k]))filters[k]=saved[k];
     ({tab,mode,band,segment,dim,measure,whMeasure,sortKey,direction,page,rankPage,lineMetric,allLines}=preferences);
     if(!dimensions.includes(dim))dim='line';
     if(!Number.isInteger(rankPage))rankPage=0;
     if(places.length<2)segment='all';
    }
    function refreshShell(){
     remember();
     $('nav').innerHTML=Object.entries(pages).map(([id,[label]])=>link('tab',label,`data-to="${id}" ${tab===id?'aria-current="page"':''}`,'tab')).join('');
     $('title').textContent=pages[tab][1];$('context').innerHTML=context();
     const applied=Object.keys(filters).filter(k=>filters[k].length);
     $('chips').innerHTML=applied.length?applied.map(k=>link('remove',`<span>${e(shownFilter(k))}</span>${ic('close',14)}`,`data-key="${k}" title="Quitar filtro"`,'chip')).join('')+link('clear','Limpiar filtros'):'';
     $('filterBtn').innerHTML=ic('filter')+'Filtros'+(applied.length?' <b>'+applied.length+'</b>':'');
     $('exportBtn').innerHTML=ic('in',17)+'Exportar CSV';$('exportBtn').disabled=!visible.length;
     $('exportBtn').title='Exportar todos los registros de los filtros generales';
     $('kpis').innerHTML=kpis();
     const missing=visible.reduce((total,r)=>total+Number(r.sales==null),0);
     $('status').hidden=!missing;
     $('status').textContent=!missing?'':missing===visible.length?
        'El ERP aún no ha informado ventas para esta selección. Verifica la sincronización de getstockmov.':
        'Ventas parciales. Faltan datos en '+n(missing)+' de '+n(visible.length)+' registros.';

    }
    function render(){
     refreshShell();
     $('view').innerHTML=!rows.length?`<section class="panel clear">${emptyView('Sin inventario disponible','Comprueba las bodegas asignadas a tu perfil y la última sincronización de getstockmov.')}</section>`:!visible.length?`<section class="panel clear">${emptyView('No hay coincidencias','Cambia los filtros para ampliar la búsqueda.')}${link('clear','Mostrar todo','','inv-btn')}</section>`:tab==='home'?home():tab==='idle'?idleView():tab==='prod'?productView():warehouseView();
     if(tab!=='home'&&visible.length)renderTable();
    }
    function nav(target,reset=true){
     $('toast').hidden=true;
     tab=target;page=0;rankPage=0;sortKey='stock';direction=-1;
     if(reset){band='all';mode='pid';segment='all';dim='line';measure='aged';whMeasure='stock'}
     render();root.scrollTo(0,0)
    }
    function changeFilter(f,target=tab){filters=f;calculate();nav(target)}
    function meter(q,total,cls='blue'){
     return `<span class="track"><i class="${cls}" style="width:${ratio(q,total)}%"></i></span>`;
    }
    function ring(){
     const total=T.stock;
     let start=0;
     const arcs=T.parts.map((q,i)=>{
       if(q<=0)return '';
       const len=100*q/total,gap=len===100?0:Math.min(.52,len*.16);
       const arc=`<circle cx="110" cy="110" r="91" fill="none" class="arc${i}" stroke-width="24" pathLength="100" stroke-dasharray="${len-gap} ${100-len+gap}" stroke-dashoffset="${-start-gap/2}" transform="rotate(-90 110 110)" data-act="age" data-value="${i}"><title>${bands[i]} · ${n(q)} uds.</title></circle>`;
       start+=len;return arc
     }).join('');
     return `<button class="donut" data-act="age" data-value="old" title="Ver inventario con 90 días o más"><svg viewBox="0 0 220 220" role="img" aria-label="Antigüedad del stock">${arcs}</svg><span><b>${perc(T.old,total)}</b><small>90 días o más</small></span></button>`;
    }
    const totalLabel = value => value === 0 ? 'Sin saldo neto' : 'Saldo por revisar';
    function agePanel(){
     const valid=T.stock>0&&T.parts.every(x=>x>=0)&&T.old<=T.stock;
     const legend=bands.map((label,i)=>link('age',`${dot(i)}<span>${label}</span><b>${n(T.parts[i])}</b><span>${valid?perc(T.parts[i],T.stock):'—'}</span>`,`data-value="${i}" title="Abrir productos de este rango" ${T.parts[i]===0&&!visible.some(x=>x.band===i)?'disabled':''}`,'ageRow')).join('');
     const note=T.old>0?`<b>${plural(T.old,'unidad','unidades')}</b> con 90 días o más desde el último movimiento.`:valid?'No hay unidades con 90 días o más desde el último movimiento.':T.stock===0?'No hay saldo neto para calcular porcentajes.':'Revisar saldos negativos antes de comparar porcentajes.';
     return `<article class="panel dark">${cap('Antigüedad del inventario','Tiempo desde el último movimiento en cada bodega',link('guide',ic('info',19),'aria-label="Cómo se calcula la antigüedad"','iconbtn'))}
     <div class="ageBody">${valid?ring():'<div class="noRing">'+totalLabel(T.stock)+'</div>'}<div class="ageList"><div class="ageHead"><span>Antigüedad</span><span>Unidades</span><span>% stock</span></div>${legend}</div></div>
     <div class="take">${ic('clock',19)}<div>${note}</div></div></article>`
    }
    function shares(){
     const first=whList.slice(0,whList.length>3?2:3);
     const other=W.size-first.length;
     const a=first.reduce((v,w)=>v+w.stock,0), b=first.reduce((v,w)=>v+w.mov,0);
     const labels=first.map(w=>e(w.key));
     const set=first.slice();
     if(other)set.push({wh:'Otras '+plural(other,'bodega'),stock:T.stock-a,mov:T.mov-b});
     const title=w=>w.key?`<b>${e(w.key)}</b> ${e(w.wh.replace(/^Bodega /,''))}`:w.wh;
     const vals=set.map(w=>{
     const k=w.wid==null?'tab':'warehouse',attr=w.wid==null?'data-to="wh"':`data-id="${w.wid}"`;
     return link(k,`<span class="compareName">${title(w)}</span><span class="paired">${[['stock','blue'],['mov','teal']].map(([m,c])=>`<span>${meter(w[m],T[m],c)}<b>${perc(w[m],T[m])}</b></span>`).join('')}</span>`,attr,'compareRow')}).join('');
     const note=other&&T.mov>0&&T.stock>0&&a<=T.stock?`<b>${labels.join(' y ')}</b> concentran el <b>${perc(a,T.stock)}</b> del stock y el <b>${perc(b,T.mov)}</b> de los movimientos.`:W.size===1?(places.length===1?`Esta bodega registra <b>${n(T.stock)} unidades</b> y <b>${plural(T.mov,'movimiento')}</b>.`:'Hay una bodega en la selección. Amplía los filtros para comparar.'):'Cada barra indica la participación sobre el total filtrado de su categoría.';
     return `<article class="panel shares">${cap('Concentración por bodega','Participación en el total de la selección',link('tab','Ver bodegas '+ic('arrow',16),'data-to="wh"'))}
     <div class="shareBody"><div class="legend"><span><i class="dot blue"></i>Stock</span><span><i class="dot teal"></i>Movimientos</span></div><div class="compareList">${vals}</div></div>
     <div class="take">${ic('layers',19)}<div>${note}</div></div></article>`
    }
    function priorities(){
     const top=order(whList,'aged')[0], t90=order(whList,'old')[0];
     const topics=[],make=(label,val,sub,action,attr)=>topics.push({label,val,sub,action,attr});
     if(top.aged>0){
       make('Revisar '+e(top.wh.replace(/^Bodega /,'')),n(top.aged)+' uds.','Más de 365 días',`Aquí se encuentra el ${perc(top.aged,T.aged)} del stock con más de 365 días sin movimiento. Revisar ventas y uso de los productos antes de reponerlos.`,`data-act="focusAge" data-id="${top.wid}" data-value="2"`);
     }else if(t90.old>0)make('Revisar '+e(t90.wh.replace(/^Bodega /,'')),n(t90.old)+' uds.','90 días o más','Contrastar estos productos con ventas recientes y pedidos pendientes antes de reponerlos.',`data-act="focusAge" data-id="${t90.wid}" data-value="old"`);
     const rob=whList.find(w=>w.stock>0&&isIncident(w));
     if(rob)make('Confirmar disponibilidad',n(rob.stock)+' uds.',e(rob.key+' · '+rob.wh),'Conciliar este saldo con el registro de incidencias antes de incluirlo en las existencias disponibles para venta.',`data-act="warehouse" data-id="${rob.wid}"`);
     if(I.length)make('Validar posibles traslados',n(T.idle)+' uds.','Frecuencia cero',W.size===1?(places.length===1?'Revisar la demanda local y consultar la disponibilidad en otras bodegas antes de decidir un traslado.':'Seleccionar más bodegas para comparar la actividad del mismo producto antes de evaluar un traslado.'):stats.yes.qty?`En otras bodegas hay actividad para ${n(stats.yes.qty)} de estas unidades. En ${n(stats.recent.qty)} de ellas, el último movimiento ocurrió hace menos de 90 días.`:'Ninguna otra bodega seleccionada registra actividad para estos productos. Revisar el historial con el responsable de inventario.','data-act="tab" data-to="idle"');
     const negative=visible.find(x=>x.stock<0);
     if(!topics.length&&!negative)make('Contrastar con ventas',n(T.stock)+' uds.','Stock de la selección','Revisar las ventas recientes y los pedidos pendientes antes de programar nuevas entradas.','data-act="tab" data-to="prod"');
     const listing=topics.map((z,i)=>`<button class="priority" ${z.attr}><span class="pnum">0${i+1}</span><strong>${z.label}</strong><span class="amount"><b>${z.val}</b><small>${z.sub}</small></span><span class="why">${z.action}</span>${ic('chevron',18)}</button>`).join('');
     return `<section class="priorities">${cap('Prioridades para gerencia','',link('guide','Criterios de lectura '+ic('info',16)))}<div class="listbox">${listing}</div>
     ${negative?link('detail',ic('alert',17)+`<span><b>Saldo por conciliar</b> &nbsp; ${e(negative.key)} · ${e(negative.name)} · ${n(negative.stock)} uds. incluidas en el stock neto.</span>${ic('arrow',16)}`,`data-id="${negative.pid}"`,'quality'):''}</section>`
    }
    function oldestStock(){
     const top=order(visible.filter(x=>x.stock>0&&x.days>365),'stock').slice(0,5);
     if(!top.length)return '';
     const total=top.reduce((a,b)=>a+b.stock,0);
     const wh=new Set(top.map(x=>x.wid)),goal=wh.size===1?e(top[0].wh):'las bodegas indicadas';
     const rows=top.map((x,i)=>link('detail',`<span class="focusname"><b>${e(x.name)}</b><small>${e(x.key)} · Último movimiento el ${date(x.date)}</small></span>${meter(x.stock,top[0].stock,'c2')}<b>${n(x.stock)} uds.</b><span>${n(x.days)} días</span>${ic('chevron',16)}`,`data-id="${x.pid}" title="${e(x.name)} · ${e(x.wh)}"`,'focusrow')).join('');
     const intro=top.length===1?'El mayor saldo':('Los '+top.length+' mayores saldos');
     const text=top.length===1?`El mayor saldo corresponde a ${goal}.`:`${intro} están en ${goal} y suman <b>${n(total)} unidades</b>${T.aged>=total?' ('+perc(total,T.aged)+' del stock de este tramo)':''}.`;
     const note=' Verificar existencias físicas y ventas recientes antes de decidir una reposición.';
     return `<section class="panel focuspanel">${cap('Productos con más de 365 días sin movimiento','Mayores saldos por producto y bodega',link('age','Ver detalle '+ic('arrow',16),'data-value="2"'))}<div class="focuslist">${rows}</div><div class="take">${ic('info',18)}<div>${text}${note}</div></div></section>`;
    }
    let lineMetric='mov',allLines=false,chartLines=[];
    function salesByLine(){
     chartLines=order(group(visible,'line').values(),lineMetric);
     const shown=allLines?chartLines:chartLines.slice(0,7);
     const max=chartLines[0]?.[lineMetric]||0;
     const isSales=lineMetric==='sales',label=isSales?'ventas':'movimientos';
     const fmt=value=>isSales?usd(value):n(value);
     const title=isSales?'Ventas por línea de producto':'Movimientos por línea de producto';
     const total=isSales?'Total en USD · '+usd(T.sales):n(T.mov)+' movimientos';
     const rows=shown.map((item,i)=>{
      const name=lineName(item.k),q=item[lineMetric];
      return link('lineSelect',`<span class="ranklabel">${e(name)}</span>${meter(q,max,isSales?'salesColor':'teal')}<b>${fmt(q)}</b><span class="muted">${perc(q,T[lineMetric])}</span>${ic('chevron',15)}`,`data-id="${i}" title="Ver productos de ${e(name)}"`,'rankrow');
     }).join('');
     const first=chartLines[0];
     const result=T[lineMetric]==null?'Sin información de ventas en esta selección.':max>0?`<b>${e(lineName(first.k))}</b> concentra el <b>${perc(max,T[lineMetric])}</b> del total de ${label}.`:`No se registran ${label} en esta selección.`;
     const more=chartLines.length>7?link('expandLines',allLines?'Ver las primeras 7':'Ver las '+n(chartLines.length)+' líneas',`aria-expanded="${allLines}"`):'';
     return `<section class="panel ranking byline" id="as26-byline">${cap(title,`${total} · ${plural(chartLines.length,'línea')} · Selecciona una barra para ver los productos.`,switcher('lineMetric',{mov:'Movimientos',sales:'Ventas (USD)'},lineMetric))}
     <div class="ranklist" tabindex="0">${rows}</div><div class="take">${ic('info',18)}<div>${result}</div>${more}</div></section>`;
    }
    function home(print=false){return `<section class="duo">${agePanel()}${shares()}</section>${priorities()}${print?'':salesByLine()+oldestStock()}`}

    function select(id,entries,value,label){
     return `<select id="as26-${id}" aria-label="${label}">${Object.entries(entries).map(([key,txt])=>`<option value="${e(key)}" ${String(value)===key?'selected':''}>${e(txt)}</option>`).join('')}</select>`
    }
    const switcher=(act,entries,value)=>`<div class="toggle">${Object.entries(entries).map(([k,name])=>link(act,name,`data-value="${k}" aria-pressed="${value===k}"`,'')).join('')}</div>`;
    const choices=(keys)=>Object.fromEntries(keys.map(k=>[k,names[k]]));
    const labelFor=(obj,dim)=>dim==='wid'?obj.key+' · '+obj.wh:dim==='pid'?obj.name:dim==='line'?lineName(obj.k):obj.k;
    // El rango de barras no afecta los totales, la escala ni la tabla inferior.
    function rankPanel(warehouse=false, zoom=false) {
        const field=warehouse?'wid':dim;
        const m=warehouse?whMeasure:measure;
        const source=warehouse?whList:field==='pid'?prodList:group(visible,field).values();
        const ordered=order(source,m);
        const total=ordered.length;
        const pageCount=Math.max(1,Math.ceil(total / barsPerPage));
        rankPage=Math.max(0,Math.min(rankPage,pageCount-1));
        const start=rankPage*barsPerPage;
        groups=ordered.slice(start,start+barsPerPage);
        const overallMax=Math.max(0,ordered[0]?.[m]??0);
        const pageMax=Math.max(0,groups[0]?.[m]??0);
        const adjustable=pageMax>0 && pageMax<overallMax;
        const enlarged=adjustable && zoom;
        const max=enlarged?pageMax:overallMax;
        const scale=adjustable ? link('rankScale',
            enlarged?'Restaurar escala':'Ampliar barras',
            `aria-pressed="${enlarged}" title="${enlarged?'Usar el máximo de la selección':'Usar el máximo de esta página sin cambiar los porcentajes'}"`,
            'textlink rank-scale') : '';
        const displayQ=q=>m==='sales'?usd(q):q==null?'—':n(m==='income'?q/100:q);
        const unit=m==='sales'?'':m==='mov'?' movimientos':' unidades';
        const title=warehouse?'Comparación de bodegas':'Concentración por '+names[field].toLowerCase();
        const metricLabels={
            stock:'Stock neto',aged:'Stock con más de 365 días',old:'Stock con 90 días o más',
            mov:'Movimientos',income:'Unidades de entrada',sales:'Ventas (USD)',idle:'Stock con frecuencia cero',
        };
        const sub=metricLabels[m]+' y participación en el total filtrado';
        const options=`<div class="opts">${warehouse?'':select('dimension',choices(dimensions),dim,'Agrupar por')}${select(warehouse?'whMetric':'metric',choices(['stock','old','aged','mov','income','sales','idle']),m,'Indicador')}</div>`;
        const plurals={wid:'bodegas',line:'líneas',brand:'marcas',pid:'productos',supplier:'proveedores'};
        const label=total===1?names[field].toLowerCase():plurals[field];
        const range=pageCount>1?`${n(start+1)}–${n(start+groups.length)} de ${n(total)}`:n(total);
        const rangeText=`<span class="bar-count" aria-live="polite"><b>${range}</b> ${label}</span>`;
        const prev=link('rankPage',ic('prev',16)+'Anterior',
            'aria-label="Página anterior del gráfico" data-by="-1"'+(rankPage===0?' disabled':''),'inv-btn rank-prev');
        const next=link('rankPage','Siguiente'+ic('chevron',16),
            'aria-label="Página siguiente del gráfico" data-by="1"'+(rankPage===pageCount-1?' disabled':''),'inv-btn rank-next');
        const pager=pageCount>1?`<div class="bar-pager" role="group" aria-label="Paginación del gráfico">
            ${prev}<span>Página <b>${n(rankPage+1)}</b> de ${n(pageCount)}</span>${next}</div>`:'';
        const color=m==='sales'?'salesColor':m==='mov'?'teal':m==='old'?'c1':m==='aged'?'c2':m==='idle'?'violet':'blue';
        const bars=groups.map((g,i)=>{
            const name=labelFor(g,field);
            const value=g[m];
            const parts=m==='stock'&&g.parts.every(x=>x>=0)
                ?g.parts.map((v,k)=>`<span class="c${k}" style="width:${ratio(v,max)}%" title="${bands[k]} · ${n(v)} uds."></span>`).join('')
                :`<span class="${color}" style="width:${ratio(value,max)}%"></span>`;
            const hint=value==null?'Sin dato':displayQ(value)+unit;
            const row=`<span class="ranklabel"><span class="rank-index">${n(start+i+1)}</span>${e(name)}</span><span class="track stack">${parts}</span><b>${displayQ(value)}</b><span class="muted">${perc(value,T[m])}</span>${ic('chevron',16)}`;
            return link('group',row,`data-id="${i}" title="${e(name)} · ${hint}"`,'rankrow');
        }).join('');
        const known=groups.filter(g=>g[m]!=null);
        const sum=known.reduce((a,g)=>a+g[m],0);
        let note='';
        if(!known.length)note='El ERP no ha informado este indicador para los registros de esta página.';
        else if(groups.length>1){
            const pct=T[m]>0 && sum>=0 && sum<=T[m]?` (${perc(sum,T[m])} del total filtrado)`:'';
            note=`Total de esta página · <b>${displayQ(sum)}${unit}</b>${pct}. `;
            if(known.length<groups.length)note+='La raya indica un dato sin informar.';
            else if(pageCount>1 && !enlarged)note+='La escala es la misma en todas las páginas.';
        }
        if(enlarged)note+=' Las barras usan el máximo de esta página. Los porcentajes siguen correspondiendo al total filtrado.';
        return `<section class="panel ranking bar-chart" id="as26-ranking">${cap(title,sub,options)}
            <div class="bar-navigation"><div class="bar-range">${rangeText}${scale}</div>${pager}</div>
            ${m==='stock'?'<div class="legend">'+bands.map((b,i)=>'<span>'+dot(i)+b+'</span>').join('')+'</div>':''}
            <div class="ranklist">${bars}</div>
            ${note?'<div class="take">'+ic('info',18)+'<div>'+note+'</div></div>':''}</section>`;
    }
    function moveRankPage(by) {
        const current=$('ranking');
        if (!current) return;
        rankPage+=by;
        current.outerHTML=rankPanel(tab==='wh');
        remember();
        const chart=$('ranking');
        const button=chart.querySelector(`[data-by="${by}"]:enabled`) || chart.querySelector('.bar-pager button:enabled');
        button?.focus({preventScroll:true});
        if(chart.getBoundingClientRect().top < root.getBoundingClientRect().top+root.querySelector('header').offsetHeight) {
            chart.scrollIntoView({block:'start'});
        }
    }
    const tablePanel=(title,sub,tools='')=>`<section id="as26-details" class="panel tablepanel">${cap(title,sub,tools)}<div id="as26-table"></div></section>`;
    function warehouseView(){
     return rankPanel(true)+tablePanel('Movimiento por bodega','Compara las participaciones de stock y movimientos. Selecciona una bodega para ver su inventario.')
    }
    function productView(){
     return rankPanel()+tablePanel('Detalle de inventario','Abre un producto para consultar su distribución. El rango de días se aplica solo a esta tabla.',`<div class="opts">${select('timeBand',Object.fromEntries(['all','old','0','1','2','3'].map(k=>['a'+k,crit[k]])),'a'+band,'Rango desde el último movimiento')}${switcher('mode',{pid:'Consolidado',rows:'Por bodega'},mode)}</div>`);
    }
    function idleView(){
     const inTransit=stats.recent.list.filter(x=>x.others.filter(y=>y.days!=null&&y.days<90).every(y=>/\btransito\b/.test(norm(y.wh)))).reduce((a,x)=>a+x.stock,0);
     const compare=stats.yes.qty===0?'Ninguna otra bodega seleccionada registra movimientos para estos productos.':`De las ${n(stats.yes.qty)} unidades, ${n(stats.recent.qty)} corresponden a productos con actividad en otra bodega hace menos de 90 días.`;
     const note=inTransit?` Para ${n(inTransit)} de ellas, la única actividad reciente figura en bodegas de tránsito. Verificar el destino final.`:' Consultar ventas y disponibilidad antes de trasladar.';

     const block=(id,title,sub,color)=>link('segment',`<span class="flowTitle">${title}</span><strong>${n(stats[id].qty)} <small>uds.</small></strong><span>${sub}</span>`,`aria-pressed="${id===segment}" data-value="${id}"`,'branch '+color);
     const branches=`<div class="flow">${block('all','Frecuencia cero',plural(stats.all.sku,'producto')+' · '+plural(I.length,'registro'),'source')}
     <svg class="tree" viewBox="0 0 100 200" preserveAspectRatio="none" aria-hidden="true"><path d="M0 100 C60 100 40 50 100 50M0 100 C60 100 40 150 100 150"/></svg>
     <div class="fork">${block('yes','Con actividad en otra bodega',plural(stats.yes.list.length,'registro')+' · '+perc(stats.yes.qty,T.idle),'has')}${block('no','Sin actividad en otra bodega',plural(stats.no.list.length,'registro')+' · '+perc(stats.no.qty,T.idle),'none')}</div>
     <svg class="tree" viewBox="0 0 100 200" preserveAspectRatio="none" aria-hidden="true"><path d="M0 50H100M0 150H100"/></svg>
     <div class="fork"><div class="explain"><h3>Comprobar la demanda</h3><p>${compare}${note}</p></div>
     <div class="explain"><h3>Revisar el historial</h3><p>Verificar el conteo físico y los movimientos en el ERP. Sin una fecha informada no se puede establecer la antigüedad.</p></div></div></div>`;
     return `<section class="panel flowpanel">${cap('¿Dónde se mueve el mismo producto?','Stock positivo y frecuencia cero en origen. Solo se comparan las bodegas seleccionadas.')}
     ${!I.length?emptyView('Sin casos en la selección','Todas las existencias positivas registran algún movimiento.'):W.size<2?`<div class="single"><b>${plural(T.idle,'unidad','unidades')} con frecuencia cero</b>${places.length>1?'<p>Selecciona otras bodegas para comparar su actividad.</p>'+link('filters','Elegir bodegas','','inv-btn'):'<p>Tu perfil tiene una bodega con datos. Puedes revisar los productos de esta bodega en la tabla.</p>'}</div>`:branches}</section>`+
     (I.length?tablePanel('Productos sin movimientos','La referencia es la bodega de mayor frecuencia. Si hay empate se elige la fecha más reciente. Abre cada producto para ver todas las opciones.',W.size>1?select('segPick',{all:'Todos los casos',yes:'Con actividad en otra bodega',recent:'Con actividad hace menos de 90 días',past:'Solo con actividad de 90 días o más',no:'Sin actividad en otras bodegas'},segment,'Comparar actividad'):''):'');
    }
    const matchesBand=r=>band==='all'||(band==='old'?r.days!=null&&r.days>=90:String(r.band)===band);
    const cols={
     wh:[['wh','Bodega'],['stock','Stock'],['mov','Movimientos'],['income','Entradas'],['sales','Ventas (USD)'],['count','SKU'],['old','≥ 90 días'],['aged','> 365 días'],['idle','Frec. cero']],
     pid:[['name','Producto'],['stock','Stock'],['income','Entradas'],['sales','Ventas (USD)'],['mov','Movimientos'],['count','Bodegas'],['aged','> 365 días'],['days','Días'],['date','Último mov.']],
     rows:[['name','Producto'],['wh','Bodega'],['stock','Stock'],['income','Entradas'],['sales','Ventas (USD)'],['mov','Movimientos'],['days','Días'],['date','Último mov.']],
     idle:[['name','Producto'],['wh','Origen'],['stock','Stock'],['other','Otra bodega con actividad'],['otherMov','Movimientos'],['otherDays','Último mov.']]
    };
    const productLabel=r=>`<strong>${e(r.name)}</strong><small>${e(r.code)} · ${e(r.brand)}</small>`;
    const whLabel=r=>`<strong>${e(r.wh)}</strong><small>${e(r.key)}</small>`;
    function cell(r,k){
     if(k==='name')return productLabel(r);
     if(k==='wh')return whLabel(r);
     if(k==='other')return r.ref?whLabel(r.ref):'—';
     if(k==='otherDays')return date(r.otherDays);
     if(k==='sales')return r.sales==null?'—':'<b class="salesText">'+usd(r.sales)+'</b>';
     if(k==='income')return r.income==null?'—':n(r.income/100);
     if(k==='date')return date(r.date);
     if(k==='days')return r.days==null?'—':r.days>365?'<b class="warn">'+n(r.days)+'</b>':n(r.days);
     if(k==='stock'||k==='mov')return `<b class="${r[k]<0?'warn':''}">${n(r[k])}</b>${tab==='wh'?'<small>'+perc(r[k],T[k])+'</small>':''}`;
     return n(r[k])
    }
    function renderTable(){
     if(!$('table'))return;
     const which=tab==='prod'?mode:tab, headers=cols[which], source=tab==='prod'?visible.filter(matchesBand):visible;
     const list=which==='wh'?whList:which==='idle'?stats[segment].list:which==='pid'?[...group(source,'pid').values()]:source;
     const amt=tab==='idle'?stats[segment].qty:tab==='prod'?source.reduce((s,r)=>s+r.stock,0):T.stock;
     tableRows=order(list,sortKey,direction);
     const size=15,count=list.length, pages=Math.ceil(count/size);page=Math.min(Math.max(0,pages-1),Math.max(0,page));
     remember();
     const offset=page*size,mod=tab==='prod'&&band!=='all';
     const guide=mod?link('allAges','Quitar rango '+ic('close',14),'','chip'):'';
     const excel=link('tableCSV',ic('in',16)+' CSV de esta tabla','title="Todas las filas de detalle, incluidas las demás páginas"','textlink');
     const statsline=`<div class="tablemeta"><div><b>${plural(count,which==='wh'?'bodega':which==='pid'?'producto':'registro')}</b> · ${n(amt)} uds. ${guide}</div>${count?excel:''}</div>`;
     const th=headers.map(([k,l],i)=>`<th class="${['name','wh','other'].includes(k)?'left':''}" ${k===sortKey?'aria-sort="'+(direction===1?'ascending':'descending')+'"':''}>${link('sort',l+ic(sortKey===k?(direction===1?'up':'down'):'sort',13),'data-key="'+k+'"','sort')}</th>`).join('');
     const body=tableRows.slice(offset,offset+size).map(r=>{
       const isWh=which==='wh',attr=`data-act="${isWh?'warehouse':'detail'}" data-id="${isWh?r.wid:r.pid}"`;
       return '<tr '+attr+'>'+headers.map(([k,l],i)=>`<td class="${['name','wh','other'].includes(k)?'left':''}">${i?cell(r,k):'<button class="rowbtn" '+attr+'>'+cell(r,k)+'</button>'}</td>`).join('')+'<td>'+ic('chevron',15)+'</td></tr>'
     }).join('');
     $('table').innerHTML=statsline+(count?`<div class="tablewrap" tabindex="0"><table><thead><tr>${th}<th></th></tr></thead><tbody>${body}</tbody></table></div>
     <div class="pager"><span>${n(offset+1)}–${n(Math.min(offset+size,count))} de ${n(count)}</span><div>${link('page',ic('prev',17),'aria-label="Página anterior" data-by="-1" '+(!page?'disabled':''),'inv-btn square')}<span>Página ${n(page+1)} de ${n(pages)}</span>${link('page',ic('chevron',17),'aria-label="Página siguiente" data-by="1" '+(page+1>=pages?'disabled':''),'inv-btn square')}</div></div>`:emptyView('No hay registros en este grupo','Selecciona otra categoría o cambia los filtros.'));
    }
    function showDialog(title,html,cls){
     const d=$('dialog');
     d.className=cls;
     d.innerHTML=`<div class="dialoghead"><h2 id="as26-dtitle">${title}</h2>${link('close',ic('close',21),'aria-label="Cerrar"','iconbtn')}</div>`+html;
     if(!d.open)d.showModal();
     d.scrollTop=0;
    }
    // Caché de la vista. La copia durable por compañía y referencia está en Odoo.
    const cards = new Map();
    async function loadCard(code) {
        if (report.local_sheet) return fetchCard(code);
        if (cards.has(code)) return cards.get(code);
        const pending = (async ()=>{
            let info = await fetchCard(code);
            // Si otra sesión está llenando la ficha, esperar a que se confirme su transacción.
            for (let i=0; info.state==='busy' && i<6 && !abort.signal.aborted; i++) {
                await new Promise(done=>setTimeout(done,Math.min(3500,1200+i*650)));
                if (abort.signal.aborted) return {state:'disabled'};
                info = await fetchCard(code);
            }
            return info;
        })();
        if (cards.size>=20) cards.delete(cards.keys().next().value);
        cards.set(code, pending);
        try {
            const result = await pending;
            if (result.state!=='ready') cards.delete(code);
            return result;
        } catch (error) {
            cards.delete(code);
            throw error;
        }
    }
    async function showProductCard(g) {
        const dialog=$('dialog'), area=dialog.querySelector('.webProduct');
        if (!area) return;
        let info;
        try { info=await loadCard(g.code); }
        catch (error) {
            const name = error?.data?.name;
            info = {state: name === 'odoo.exceptions.AccessError' ? 'forbidden' :
                name === 'odoo.exceptions.MissingError' ? 'missing' :
                error?.data ? 'read_error' : 'connection_error'};
        }
        if (!info?.state) info = {state:'read_error'};
        if (abort.signal.aborted || !area.isConnected || !dialog.open) return;
        const status=area.querySelector('.webStatus');
        status.setAttribute('aria-busy','false');
        if (info.state==='disabled') {status.remove();return}
        if (info.state!=='ready') {
            const messages = {
                busy: 'Se está guardando la ficha. Vuelve a abrir el producto en unos instantes.',
                ambiguous: 'No hay una coincidencia única para esta referencia interna. Revisa el SKU en Odoo.',
                forbidden: 'Tu usuario no tiene acceso a los datos de esta ficha en Odoo.',
                missing: 'La ficha cambió o se eliminó. Actualiza la vista para volver a consultarla.',
                empty: 'Odoo encontró el producto sin imagen, atributos ni descripción comercial disponibles.',
                invalid_photo: 'Odoo encontró el producto, pero no pudo interpretar la imagen.',
                read_error: 'Odoo no pudo leer la ficha. Revisa el registro del servidor para este SKU.',
                connection_error: 'No se pudo completar la consulta. Vuelve a abrir el producto.',
                unavailable: 'La tienda web no devolvió la ficha del producto.',
                not_found: 'No se encontró un producto activo con esta referencia interna en Odoo.',
            };
            status.textContent = messages[info.state] || messages.read_error;
            return;
        }
        if (info.photo) {
            const button=document.createElement('button');
            button.type='button';
            button.className='webPhoto';
            button.dataset.act='photoSize';
            button.setAttribute('aria-expanded','false');
            button.setAttribute('aria-label','Ampliar imagen del producto');
            const img=document.createElement('img');
            img.alt=g.name;
            img.decoding='async';
            img.src='data:image/jpeg;base64,'+info.photo;
            button.append(img);
            area.prepend(button);
            area.classList.add('withPhoto');
        }
        const attrs=info.attributes||[];
        const specs=rows=>'<dl class="productSpecs">'+rows.map(([key,value])=>
            '<div><dt>'+e(key)+'</dt><dd>'+e(value)+'</dd></div>').join('')+'</dl>';
        const description=info.description||'';
        const long=description.length>325;
        const intro=long?description.slice(0,310).replace(/\s+\S*$/,'')+'…':description;
        const more=long||attrs.length>3;
        const label=attrs.length>3?'Ficha técnica ('+n(attrs.length)+' atributos)':'Descripción completa';
        status.innerHTML=(intro?'<p class="productCopy">'+e(intro)+'</p>':'')+
            (attrs.length?specs(attrs.slice(0,3)):'')+
            (more?'<details class="productMore"><summary>'+label+'</summary>'+
                (long?'<p class="productCopy">'+e(description)+'</p>':'')+
                (attrs.length>3?specs(attrs.slice(3)):'')+'</details>':'');
        status.classList.toggle('longCopy',long);
        if (!attrs.length && !intro) status.remove();
    }
    function productDetail(id){
     const g=P.get(id),list=order(g.items,'stock'),valid=g.stock>0;
     const heading=`<div class="productIntro"><h3>${e(g.name)}</h3><p>${e(g.code)} &nbsp; · &nbsp; ${e(lineName(g.line))} &nbsp; · &nbsp; ${e(g.brand)}</p>${showSupplier?'<p>Proveedor &nbsp; <b>'+e(g.supplier)+'</b></p>':''}</div>`;
     const card=report.web_detail && fetchCard;
     const intro=card?'<div class="webProduct"><div class="webInfo">'+heading+
       '<div class="webStatus" aria-live="polite" aria-busy="true">Cargando ficha del producto…</div></div></div>':heading;
     const fields=[['Stock neto',n(g.stock)],['Entradas',g.income==null?'—':n(g.income/100)],['Ventas (USD)',usd(g.sales)],['Movimientos',n(g.mov)],['Último movimiento',date(g.date)]];
     const summary=fields.map(([k,v])=>`<div><span>${k}</span><b>${v}</b></div>`).join('');
     const body=list.map(r=>`<tr class="${r.idle?'highlight':''}"><td class="left">${whLabel(r)}</td><td><b>${n(r.stock)}</b></td><td class="dist"><div>${meter(r.stock,g.stock)}${perc(r.stock,g.stock)}</div></td><td>${cell(r,'income')}</td><td>${cell(r,'sales')}</td><td>${n(r.mov)}</td><td>${cell(r,'days')}</td><td>${date(r.date)}</td></tr>`).join('');
     showDialog('Distribución del producto',`<div class="dialogbody">${intro}<div class="tinyKpis">${summary}</div><h3>Existencias en ${plural(list.length,'bodega')}</h3><p>Incluye todas las fechas de las bodegas filtradas. El porcentaje se calcula sobre el stock neto de este producto.</p>
     <div class="tablewrap"><table><thead><tr><th class="left">Bodega</th><th>Stock</th><th>Distribución</th><th>Entradas</th><th>Ventas (USD)</th><th>Movimientos</th><th>Días</th><th>Último mov.</th></tr></thead><tbody>${body}</tbody></table></div>
     ${g.idle?'<p>Las filas en ámbar indican stock positivo con frecuencia cero.</p>':''}${!valid?'<p class="warn">El total no es positivo. Conciliar el saldo antes de interpretar la distribución.</p>':''}</div>`,'wide');
     if(card)showProductCard(g);
    }
    function guide(){
     showDialog('Guía de lectura',`<div class="dialogbody guide">
     <h3>Alcance del informe</h3>
     <p>El informe utiliza la última sincronización de getstockmov disponible en Odoo para <b>${e(report.company)}</b>. El perfil ${e(roleLabel)} tiene acceso a ${plural(places.length,'bodega')} con ${plural(rows.length,'registro')}. Los gráficos, el detalle por producto, las exportaciones y el resumen impreso se limitan a ese alcance.</p>
     <p>${e(syncLabel)}. La hora usa la zona del navegador. La fecha de cada movimiento procede del ERP.</p>
     <p>${['administrador','gerente_ventas'].includes(report.role)?'Actualizar información vuelve a consultar la API de stock.':'Recargar vista consulta los últimos registros sincronizados en Odoo.'} Los filtros se conservan al recargar esta vista.</p>
     <p><b>Bodegas.</b> El informe se abre con todas las bodegas autorizadas. Los accesos rápidos permiten comparar las dos con más stock o excluirlas. El acceso de incidencias aparece si el nombre de alguna bodega contiene robo, hurto o incidencia. La selección cambia el informe al pulsar <b>Aplicar filtros</b>.</p>
     <h3>Qué mide cada indicador</h3>
     <p><b>Stock neto.</b> Suma las existencias de las bodegas filtradas, incluidos los saldos negativos. Puede incluir bodegas de incidencias, tránsito y muestras. Verifica su disponibilidad comercial.</p>
     <p><b>Productos únicos.</b> Cada código de producto (SKU) cuenta una vez, aunque esté en varias bodegas.</p>
     <p><b>Entradas.</b> Unidades que el ERP registra como ingresos. Se omiten los valores ausentes. No representan dinero.</p>
     <p><b>Ventas (USD).</b> Suma de los importes en dólares estadounidenses que el ERP informa por producto y bodega. Los importes se suman en centavos y se muestran con dos decimales. La fuente no define el período de acumulación. Selecciona una barra en el gráfico por línea para abrir los productos de esa línea.</p>
     <p><b>Movimientos.</b> Suma del campo Frecuencia. La fuente no especifica el período acumulado de las entradas ni de los movimientos. Una frecuencia alta por sí sola no permite estimar ventas, rotación ni demanda.</p>
     <h3>Antigüedad y actividad</h3>
     <p>Los rangos clasifican las unidades según los días desde el último movimiento del producto en cada bodega. Una fecha reciente en otra bodega no cambia ese cálculo. La antigüedad individual de cada unidad se desconoce.</p>
     <p>El indicador de 90 días o más incluye el tramo de más de 365 días. Estos cortes orientan la revisión. No determinan obsolescencia. Los registros sin fecha se muestran por separado. Una raya en Ventas o Entradas indica un dato ausente. Un cero indica que el ERP informó un valor de cero.</p>
     <p><b>Sin movimientos.</b> Stock positivo con frecuencia cero. El análisis contrasta el mismo código en las bodegas seleccionadas. La columna de referencia prioriza mayor frecuencia y luego fecha más reciente. Revisa las ventas y el tipo de ubicación antes de autorizar un traslado.</p>
     <h3>Cómo explorar</h3>
     <p>Elige filtros generales para recalcular las cuatro secciones. Comparación de bodegas y Concentración muestran hasta 15 resultados por página. Anterior y Siguiente cambian las barras sin alterar los totales ni la tabla. Ampliar barras ajusta la escala a los valores de la página actual. Al cambiar de página se recupera la escala general. Una barra de bodega abre sus productos. Una fila de producto muestra su distribución. El consolidado suma las existencias por código y muestra el movimiento más reciente del grupo. En la vista por bodega se ve la fecha local.</p>
     <p>La longitud de las barras de participación usa una escala del 0 al 100 %. Los gráficos de clasificación usan el máximo del indicador. Los porcentajes siempre toman el total filtrado. El redondeo puede producir diferencias de una décima.</p>
     <p><b>Exportar CSV</b> incluye todas las combinaciones filtradas de producto y bodega y los ${showSupplier?13:12} campos visibles para tu perfil. El CSV de cada tabla se limita a su selección, en todas las páginas y con el mismo nivel de detalle por bodega. La impresión genera un resumen gerencial con los filtros generales.</p>
     <p class="fine">Fuente de criterios · Analytics Sales, Gerente de ventas para Odoo 18, versión 18.0.1.0.31. Se usa nLinea para los gráficos. Se excluyen Costo y el código Linea.</p></div>`,'reading');
    }
    const whSorted=[...places].sort((a,b)=>locale(a.wh,b.wh));
    const options={};
    for(const k of filterKeys)options[k]=[...new Set(products.map(r=>r[k]))].sort(locale);
    // Los accesos rápidos se calculan solo sobre las bodegas devueltas por Odoo.
    const firstPair=order(group(rows,'wid').values(),'stock').slice(0,2).map(w=>w.wid);
    const specials=places.filter(isIncident);
    const presets=[['all','Todas']];
    if(places.length>2){
     const pairNames=firstPair.map(id=>places[id].key).join(' y ');
     presets.push(['pair','Solo '+pairNames],['except','Excluir '+pairNames]);
    }
    if(specials.length && specials.length<places.length){
     presets.push(['noIncident',specials.length===1?'Excluir '+specials[0].key:'Excluir incidencias']);
    }
    function openFilters(){
     modal={...filters,wh:[...filters.wh]};
     const controls=filterKeys.map((k,i)=>`<label>${names[k]}${select('f'+k,{'':['Todas las líneas','Todas las marcas','Todos los proveedores'][i],...Object.fromEntries(options[k].map(v=>[v,k==='line'?lineName(v):v]))},modal[k],names[k])}</label>`).join('');
     showDialog('Filtros del informe',`<div class="dialogbody filters"><label>Buscar producto<input type="search" id="as26-fq" value="${e(filters.q)}" placeholder="${showSupplier?'Nombre, código o proveedor':'Nombre, código o marca'}" maxlength="150"></label>
     <div class="fields">${controls}</div><div class="whpick"><b>Bodegas</b><span id="as26-howmany"></span></div><div class="presets">
     ${presets.map(([k,l])=>link('preset',e(l),'data-value="'+k+'"','chip')).join('')}</div>
     <input type="search" id="as26-wq" placeholder="Buscar por nombre o código de bodega" aria-label="Buscar bodega"><div id="as26-checks"></div></div>
     <div class="dialogfoot">${link('resetDraft','Restablecer')}<span id="as26-fcounter"></span>${link('apply','Aplicar filtros','','inv-btn primary')}</div>`,'picker');
     fillChecks();$('fq').focus()
    }
    function fillChecks(){
     const q=norm($('wq').value);
     $('checks').innerHTML=whSorted.filter(w=>norm(w.key+' '+w.wh).includes(q)).map(w=>`<label><input type="checkbox" value="${w.wid}" ${modal.wh.includes(w.wid)?'checked':''}><b>${e(w.key)}</b> ${e(w.wh)}</label>`).join('')||'<p>Sin coincidencias</p>';
     $('checks').scrollTop=0;draftCount()
    }
    function draftCount(){
     $('howmany').textContent=modal.wh.length&&modal.wh.length<places.length?plural(modal.wh.length,'seleccionada'):'Todas las autorizadas';
     $('fcounter').textContent=plural(filterRows(modal).length,'registro');
    }
    function notify(msg){
     $('toast').textContent=msg;$('toast').hidden=false;clearTimeout(notify.timer);notify.timer=setTimeout(()=>$('toast').hidden=true,3200)
    }
    function download(detail){
     const list=detail?tableRows.flatMap(x=>x.items||[x]):visible;
     if(!list.length)return;
     const quote=x=>'"'+(typeof x==='string'&&/^[=+@\t\r-]/.test(x)?"'":"")+String(x??'').replaceAll('"','""')+'"';
     const header=['Stock','producto','nProducto','Bodega','nBodega','nLinea','Marca',...(showSupplier?['Proveedor']:[]),'Fecha','Dias','Ingresos','Frecuencia','Ventas (USD)'];
     const lines=list.map(r=>{
      const fields=[r.stock,r.code,r.name,r.key,r.raw,r.line,r.brand,...(showSupplier?[r.supplier]:[]),r.date?date(r.date):'',r.days,r.income==null?'':r.income/100,r.mov];
      // Mantener una columna numérica en el CSV, sin símbolo ni separador de miles.
      const amount=r.sales==null?'':(r.sales/100).toFixed(2);
      return fields.map(quote).join(';')+';"'+amount+'"';
     });
     const csv=[header.map(quote).join(';'),...lines].join('\r\n');
     const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));a.download='Inventario_'+(detail?pages[tab][0].replaceAll(' ','_')+'_':'')+fileDate+'.csv';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),5000);notify(plural(list.length,'registro')+' en el CSV')
    }
    let printContainer;
    function finishPrint(){
     printContainer?.remove();
     printContainer=null;
    }
    function printSummary(){
     if(!root.isConnected || !root.getClientRects().length)return;
     finishPrint();
     printContainer=document.createElement('section');
     printContainer.className='as-stock-view as26-printing';
     const pageRule=document.createElement('style');
     pageRule.textContent='@page { size:A4 portrait; margin:11mm; }';
     const out=document.createElement('div');
     out.id='as26-printout';
     printContainer.append(pageRule,out);
     document.body.appendChild(printContainer);

     const partial=$('status').hidden?'':'<p class="quality">'+e($('status').textContent)+'</p>';
     const labels=Object.keys(filters).filter(k=>filters[k].length).map(k=>k==='wh'?filters.wh.map(id=>places[id].key).join(', '):shownFilter(k));
     const top=order(visible.filter(x=>x.stock>0&&x.days>365),'stock').slice(0,5);
     const topSum=top.reduce((s,x)=>s+x.stock,0);
     const printNote=top.length>1&&T.aged>=topSum?`<p>Estos ${top.length} saldos suman <b>${n(topSum)} unidades</b>, el ${perc(topSum,T.aged)} de las existencias con más de 365 días sin movimiento.</p>`:'';
     const ranking=top.length?`<section class="printRanking"><h2>Mayores saldos con más de 365 días desde el último movimiento</h2><table><thead><tr><th class="left">Producto</th><th>Bodega</th><th>Stock</th><th>Días</th></tr></thead><tbody>${top.map(r=>`<tr><td class="left">${e(r.name)}</td><td>${e(r.key)}</td><td><b>${n(r.stock)}</b></td><td>${n(r.days)}</td></tr>`).join('')}</tbody></table>${printNote}</section>`:'';
     out.innerHTML=`<div class="printhead"><strong>Analytics Sales &nbsp; / &nbsp; ${e(report.company)}</strong><span>USO INTERNO</span></div><h1>Análisis de inventario</h1><div class="subline">${context()}</div>${labels.length?'<p>'+e(labels.join(' · '))+'</p>':''}<div class="printKpis">${kpis()}</div>${partial}${T?home(true)+ranking:'Sin registros en esta selección.'}
     <p class="method">Fuente · getstockmov de Analytics Sales. Última sincronización de Odoo. Las fechas y los días provienen del ERP. Las entradas son unidades. Las ventas se expresan en dólares estadounidenses (USD). La frecuencia cuenta movimientos. La fuente no precisa el período. La antigüedad se calcula por producto y bodega. El stock neto incluye ubicaciones de uso especial. Validar qué unidades están disponibles para venta.</p>`
    }
    function tableFocus(){
     const el=$('details');if(el)el.scrollIntoView({block:'start'})
    }
    function ageView(v,wh){
     if(wh!=null){filters.wh=[wh];calculate()}
     mode='rows';band=v;dim='pid';measure=v==='2'?'aged':v==='old'?'old':v==='3'?'idle':'stock';nav('prod',false);tableFocus()
    }
    function selectWh(w){changeFilter({...filters,wh:[w]},'prod')}
    function setSegment(v){segment=v;page=0;render();tableFocus()}
    $('guideBtn').innerHTML=ic('guide',18)+'<span>Guía</span>';$('printBtn').innerHTML=ic('print',19);
    listen(root, 'click',ev=>{
     const el=ev.target.closest('[data-act]');if(!el||el.disabled)return;
     const {act,to,key,value,id,by}=el.dataset,idx=Number(id);
     switch(act){
     case 'tab':nav(to);break;
     case 'lineMetric':lineMetric=value;remember();$('byline').outerHTML=salesByLine();break;
     case 'expandLines':allLines=!allLines;remember();$('byline').outerHTML=salesByLine();$('byline').scrollIntoView({block:'nearest'});break;
     case 'lineSelect':{
        const line=chartLines[idx].k;
        filters={...filters,line};calculate();mode='pid';measure=lineMetric;band='all';dim='pid';nav('prod',false);
        sortKey=lineMetric;renderTable();break
     }
     case 'filters':openFilters();break;
     case 'guide':guide();break;
     case 'photoSize':{
        const large=el.closest('.webProduct').classList.toggle('photoLarge');
        el.setAttribute('aria-expanded',String(large));
        el.setAttribute('aria-label',large?'Reducir imagen del producto':'Ampliar imagen del producto');
        $('dialog').scrollTop=0;
        break
     }
     case 'close':$('dialog').close();break;
     case 'print':window.print();break;
     case 'csv':case 'tableCSV':download(act==='tableCSV');break;
     case 'remove':changeFilter({...filters,[key]:key==='wh'?[]:''});break;
     case 'clear':changeFilter(empty());break;
     case 'apply':$('dialog').close();if(modal.wh.length===places.length)modal.wh=[];changeFilter({...modal,q:modal.q.trim()});break;
     case 'resetDraft':modal=empty();for(const k of ['q',...filterKeys])$('f'+k).value='';$('wq').value='';fillChecks();break;
     case 'preset':modal.wh=places.filter(w=>value==='pair'?firstPair.includes(w.wid):value==='except'?!firstPair.includes(w.wid):value==='noIncident'?!isIncident(w):false).map(w=>w.wid);$('wq').value='';fillChecks();break;
     case 'warehouse':selectWh(idx);break;
     case 'detail':productDetail(idx);break;
     case 'age':ageView(value);break;
     case 'focusAge':ageView(value,idx);break;
     case 'rankScale':{
       $('ranking').outerHTML=rankPanel(tab==='wh',el.getAttribute('aria-pressed')!=='true');
       $('ranking').querySelector('.rank-scale')?.focus({preventScroll:true});
       break
     }
     case 'rankPage':moveRankPage(Number(by));break;
     case 'group':{
       const g=groups[idx];
       if(tab==='wh')selectWh(g.k);
       else if(dim==='pid')productDetail(g.k);
       else {filters[dim]=g.k;calculate();dim='pid';page=0;rankPage=0;render();root.scrollTo(0,0)}
       break
     }
     case 'segment':setSegment(value);break;
     case 'allAges':band='all';page=0;render();tableFocus();break;
     case 'mode':mode=value;sortKey=value==='pid'?'stock':'mov';direction=-1;page=0;render();tableFocus();break;
     case 'sort':direction=key===sortKey?-direction:['wh','name','other'].includes(key)?1:-1;sortKey=key;page=0;renderTable();break;
     case 'page':page+=Number(by);renderTable();tableFocus();break;
     }
    });
    listen(root, 'change',ev=>{
     const x=ev.target,v=x.value;
     if(x.closest('#as26-checks')){
       const num=Number(v);modal.wh=x.checked?[...modal.wh,num]:modal.wh.filter(id=>id!==num);draftCount();return
     }
     if(x.id.startsWith('as26-f')&&filterKeys.includes(x.id.slice(6))){modal[x.id.slice(6)]=v;draftCount();return}
     switch(x.id.slice(5)){
       case 'dimension':if(dimensions.includes(v)){dim=v;rankPage=0;render()}break;
       case 'whMetric':whMeasure=v;rankPage=0;render();break;
       case 'metric':measure=v;rankPage=0;render();break;
       case 'segPick':setSegment(v);break;
       case 'timeBand':band=v.slice(1);page=0;renderTable();break;
     }
    });
    listen(root, 'input',ev=>{
     if(ev.target.id==='as26-fq'){modal.q=ev.target.value;draftCount()}
     if(ev.target.id==='as26-wq')fillChecks();
    });
    listen($('dialog'), 'click',ev=>{if(ev.target===$('dialog')){const b=$('dialog').getBoundingClientRect();if(ev.clientX<b.left||ev.clientX>b.right||ev.clientY<b.top||ev.clientY>b.bottom)$('dialog').close()}});
    listen($('dialog'), 'keydown',ev=>{if(ev.key==='Enter'&&ev.target.id==='as26-fq') {ev.preventDefault();$('dialog').querySelector('[data-act="apply"]').click()}});
    listen(window,'beforeprint',printSummary);
    listen(window,'afterprint',finishPrint);
    restore();
    calculate();
    render();
    return () => {
        abort.abort();
        clearTimeout(notify.timer);
        if($('dialog')?.open)$('dialog').close();
        finishPrint();
    };
}
