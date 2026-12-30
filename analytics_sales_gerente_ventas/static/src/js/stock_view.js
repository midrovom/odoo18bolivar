/** @odoo-module **/

export function mountStockView(root, report, preferences) {
    const controller = new AbortController();
    const { signal } = controller;
    const $ = selector => root.querySelector(selector);
    const $$ = selector => [...root.querySelectorAll(selector)];
    const paths = {
     help:'<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 4.2 1.8c-1.1.8-1.7 1-1.7 2.5M12 17h.01"/>',
     info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
     down:'<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
     up:'<path d="M12 20V4M5 11l7-7 7 7"/>',arrow:'<path d="M12 4v16m-7-7 7 7 7-7"/>',
     reset:'<path d="M3 10a9 9 0 1 1 1.5 7M3 4v6h6"/>',search:'<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
     close:'<path d="m6 6 12 12M18 6 6 18"/>',check:'<path d="m5 12 4 4L19 6"/>',
     warehouse:'<path d="m3 21 0-13 9-5 9 5v13H3Zm4 0V10h10v11M7 14h10m-10 4h10"/>',
     cube:'<path d="M3 7l9-5 9 5v10l-9 5-9-5Zm0 0 9 5 9-5M12 12v10M7.5 4.5l9 5"/>',
     line:'<path d="m12 3 10 5-10 5L2 8Zm-10 9 10 5 10-5M2 16l10 5 10-5"/>',
     brand:'<path d="M3 3h9l9 9-9 9-9-9Z"/><circle cx="8" cy="8" r="1.4"/>',
     supplier:'<path d="M2 17h2m4 0h8m4 0h2v-6l-4-4h-3m0 10V4H2v13M15 12h7"/><circle cx="6" cy="17" r="2.3"/><circle cx="18" cy="17" r="2.3"/>',
     sort:'<path d="M8 9V4m-3 3 3-3 3 3M16 4v16m-3-3 3 3 3-3M8 7v13"/>',
     chevron:'<path d="m6 9 6 6 6-6"/>',right:'<path d="m9 6 6 6-6 6"/>',
     rank:'<path d="M3 20h18M5 16v-5h3v5m3 0V4h3v12m3 0V8h3v8"/>',
     pause:'<circle cx="12" cy="12" r="9"/><path d="M10 9v6m4-6v6"/>',
     expand:'<path d="M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5"/>',
     collapse:'<path d="M9 4v5H4m11-5v5h5M9 20v-5H4m11 5v-5h5"/>',
     filter:'<path d="M3 5h18l-7 8v6l-4 2v-8Z"/>',
     calendar:'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18"/>',
     more:'<path d="M5 12h14m-7-7 7 7-7 7"/>'
    };
    function ic(key,n=17,cl=''){return `<svg aria-hidden="true" class="${cl}" width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${paths[key]}</svg>`}
    for (const el of $$('[data-icon]')) {
        if (!el.querySelector('svg')) el.insertAdjacentHTML('afterbegin', ic(el.dataset.icon, el.classList.contains('stockbadge') ? 21 : 17));
    }
    $('#as23-selectors').replaceChildren();
    function escapeHtml(value){return String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
    const e=escapeHtml, norm=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/\s+/g,' ').trim();
    const nf=new Intl.NumberFormat('es-EC',{maximumFractionDigits:2}), compareStr=new Intl.Collator('es',{numeric:true,sensitivity:'base'}).compare;
    const n=x=>x==null?'—':nf.format(x);
    const fmtDate=x=>x?x.split('-').reverse().join('/'):'—';
    const pct=(v,t)=>v!=null&&t>0&&v>=0?(v&&v*100/t<0.01?'&lt;0,01 %':n(v*100/t)+' %'):'—';
    const uniq=(rows,key)=>new Set(rows.map(r=>r[key])).size;
    const { catalog, warehouses: sites, rows: raw } = report;
    const productIds = new Map();
    for (const [code] of catalog) {
        if (!productIds.has(code)) productIds.set(code, productIds.size);
    }
    const products=catalog.map(([code,name,line,brand,supplier])=>({code,name,line,brand,supplier,pid:productIds.get(code),search:norm([code,name,supplier,brand,line].join(' '))}));
    const places=sites.map(([code,name],id)=>({wid:id,wh:name,wcode:code}));
    const all=raw.map(([p,w,stock,income,freq,date,days,sales=null],id)=>({...products[p],...places[w],id,stock,income,freq,date,days,sales}));
    const emptyFilters=()=>({q:'',wh:new Set(),line:'',brand:'',supplier:''});
    let filters=emptyFilters(), visible=[], byProduct,byPlace,totals, idle=[], mode='all', picker=null, debounce=0;

    const defs={
     wh:{title:'Bodegas',label:'Todas las bodegas',icon:'warehouse',options:places.map(w=>[w.wid,w.wh,w.wcode]).sort((a,b)=>compareStr(a[1],b[1]))},
     line:{title:'Línea',label:'Todas las líneas',icon:'line'},brand:{title:'Marca',label:'Todas las marcas',icon:'brand'},
     supplier:{title:'Proveedor',label:'Todos los proveedores',icon:'supplier'}
    };
    for(const [key,s] of Object.entries(defs)){
     if(key!=='wh') s.options=[...new Set(products.map(p=>p[key]))].sort(compareStr).map(x=>[x,x,'']);
     $('#as23-selectors').insertAdjacentHTML('beforeend',`<div class="control" id="as23-c-${key}"><span class="stock-label" id="as23-l-${key}">${s.title}</span><button type="button" id="as23-p-${key}" class="fieldpick" data-pick="${key}" aria-expanded="false" aria-labelledby="as23-l-${key} as23-v-${key}">${ic(s.icon)}<span id="as23-v-${key}"></span>${ic('chevron',15)}</button></div>`);
    }
    const saved = preferences.filters;
    if (saved) {
        $('#as23-search').value = saved.q;
        filters.wh = new Set(places.filter(w => saved.wh.includes(w.wcode)).map(w => w.wid));
        for (const key of ['line','brand','supplier']) {
            if (defs[key].options.some(option => option[0] === saved[key])) filters[key] = saved[key];
        }
    }
    const pairCodes = ['BPC', 'BVD'];
    const allowPair = sites.length > 2 && pairCodes.every(code => places.some(w => w.wcode === code));
    function syncFilters(){
     preferences.filters = {...filters, wh:[...filters.wh].map(wid => places[wid].wcode)};
     const list=[];
     for(const [key,s] of Object.entries(defs)){
       const multiple=key==='wh', val=filters[key], active=multiple?val.size>0:!!val;
       const caption=active?(multiple?(val.size>1?n(val.size)+' bodegas':places[[...val][0]].wh):val):s.label;
       $('#as23-v-'+key).textContent=caption;
       $('#as23-p-'+key).title=caption;
       $('#as23-p-'+key).classList.toggle('chosen',active);
       if(active){
          if(multiple && val.size<=4) for(const wid of val)list.push(`<button type="button" class="chip" data-unpick="wh" data-wid="${wid}"><span class="truncate">${e(places[wid].wh)}</span>${ic('close',13)}</button>`);
          else list.push(`<button type="button" class="chip" data-unpick="${key}"><span class="truncate">${e(caption)}</span>${ic('close',13)}</button>`);
       }
     }
     $('#as23-active').innerHTML=list.join('');
     $('#as23-clearSearch').hidden=!$('#as23-search').value;
    }

    function closePicker(focus=false){
     if(!picker)return;
     const btn=$('#as23-p-'+picker.key);
     btn.setAttribute('aria-expanded','false');
     picker.el.remove();picker=null;
     if(focus)btn.focus();
    }

    function makeOptions(){
     const {el,key,pending}=picker, multi=key==='wh', s=defs[key], q=norm(el.querySelector('input').value);
     const opts=el.querySelector('.choices'), top=opts.scrollTop;
     const markup=s.options.map(([value,label,code],index)=>{
       if(q&&!norm(label+' '+code).includes(q))return '';
       const checked=multi?pending.has(value):filters[key]===value;
       return `<button type="button" class="opt" data-opt="${index}" ${multi?'role="checkbox" aria-checked':'role="option" aria-selected'}="${checked}">${multi?`<span class="box">${checked?ic('check',13):''}</span>`:''}<span>${e(label)}</span>${code?`<small>${e(code)}</small>`:checked?ic('check',15):''}</button>`;
     }).join('');
     opts.innerHTML=(!multi&&!q?`<button type="button" class="opt" role="option" aria-selected="${!filters[key]}" data-opt="-1">${s.label}</button>`:'')+(markup||'<div class="empty">Sin coincidencias</div>');
     opts.scrollTop=top;
     if(multi)el.querySelector('.applybar span').textContent=pending.size&&pending.size<sites.length?n(pending.size)+' de '+sites.length+' bodegas':'Todas las bodegas';
    }

    function openPicker(key){
     const was=picker?.key;closePicker(); if(was===key)return;
     const def=defs[key], btn=$('#as23-p-'+key), multi=key==='wh', el=document.createElement('div');
     el.className='pop';el.setAttribute('role','dialog');el.setAttribute('aria-label',def.title);
     const helpPresets=`<div class="presets"><button type="button" data-set="all">Todas</button>${allowPair?'<button type="button" data-set="only">Solo BPC y BVD</button><button type="button" data-set="exclude">Excluir BPC y BVD</button>':''}</div>`;
     el.innerHTML=`<div class="inputwrap">${ic('search',16)}<input type="search" autocomplete="off" aria-label="Buscar en ${def.title}" placeholder="Buscar ${def.title.toLowerCase()}…"></div>${multi?helpPresets:''}<div class="choices" role="${multi?'group':'listbox'}" aria-label="${def.title}"></div>${multi?'<div class="applybar"><span></span><button type="button" class="primary" data-apply>Aplicar</button></div>':''}`;
     $('#as23-c-'+key).append(el);picker={el,key,pending:new Set(filters.wh)};
     btn.setAttribute('aria-expanded','true');makeOptions();
     if(el.getBoundingClientRect().right>root.getBoundingClientRect().right-10)el.classList.add('right');
     const left = root.getBoundingClientRect().left;
     if(el.getBoundingClientRect().left<left+10)el.style.left=(left+12-btn.getBoundingClientRect().left)+'px';
     const input=el.querySelector('input');
     input.focus({preventScroll:true});
     input.oninput=()=>{makeOptions();el.querySelector('.choices').scrollTop=0};
     el.addEventListener('click',event=>{
       const b=event.target.closest('button');if(!b)return;
       if(b.hasAttribute('data-apply')){
         filters.wh=picker.pending.size===places.length?new Set():new Set(picker.pending);
       }else if(b.hasAttribute('data-set')){
         const keyset=b.dataset.set;
         picker.pending=new Set(places.filter(x=>keyset==='all'?false:(keyset==='only')===pairCodes.includes(x.wcode)).map(x=>x.wid));
         input.value='';makeOptions();return;
       }else if(b.hasAttribute('data-opt')){
         const option=def.options[Number(b.dataset.opt)]?.[0]??'';
         if(multi){
           const set=picker.pending;
           if(set.has(option))set.delete(option);else set.add(option);
           b.setAttribute('aria-checked',String(set.has(option)));b.querySelector('.box').innerHTML=set.has(option)?ic('check',13):'';
           el.querySelector('.applybar span').textContent=set.size&&set.size<sites.length?n(set.size)+' de '+sites.length+' bodegas':'Todas las bodegas';
           return;
         }
         filters[key]=option;
       }else return;
       closePicker(true);applyFilters();
     });
     el.onkeydown=event=>{
      if(event.key==='Enter'&&event.target===input){event.preventDefault();el.querySelector('.opt')?.click()}
      if(['ArrowDown','ArrowUp'].includes(event.key)){
        event.preventDefault();const opts=[...el.querySelectorAll('.opt')],index=opts.indexOf(document.activeElement);
        opts[Math.max(0,Math.min(opts.length-1,index+(event.key==='ArrowUp'?-1:1)))]?.focus();
      }
     };
    }

    function seed(extras){return {...extras,stock:0,income:null,sales:null,missingSales:0,freq:0,date:null,days:null,rows:[]}}

    function add(a,r){
     a.stock+=Math.round(r.stock*100);
     if(r.income!=null)a.income=(a.income??0)+Math.round(r.income*100);
     if(r.sales!=null)a.sales=(a.sales??0)+Math.round(r.sales*100);
     else a.missingSales++;
     a.freq+=r.freq;
     if(r.date&&(!a.date||r.date>a.date)){a.date=r.date;a.days=r.days}
     a.rows.push(r);
    }

    function finish(a){a.stock/=100;if(a.income!==null)a.income/=100;if(a.sales!==null)a.sales/=100;a.places=a.rows.length;return a}

    function alternate(a,b){return b.freq-a.freq||compareStr(b.date||'',a.date||'')||compareStr(a.wh,b.wh)}

    function compute(){
     const tokens=norm(filters.q).split(' ').filter(Boolean);
     visible=all.filter(r=>(!filters.wh.size||filters.wh.has(r.wid))&&['brand','line','supplier'].every(k=>!filters[k]||filters[k]===r[k])&&tokens.every(x=>r.search.includes(x)));
     byProduct=new Map();byPlace=new Map();totals=seed({});
     for(const r of visible){
       if(!byProduct.has(r.pid))byProduct.set(r.pid,seed({id:r.pid,pid:r.pid,code:r.code,name:r.name,line:r.line,brand:r.brand,supplier:r.supplier}));
       if(!byPlace.has(r.wid))byPlace.set(r.wid,seed({...places[r.wid],id:r.wid}));
       add(byProduct.get(r.pid),r);add(byPlace.get(r.wid),r);add(totals,r);
     }
     for(const group of [byPlace,byProduct])group.forEach(finish);
     finish(totals);
     idle=visible.filter(r=>r.stock>0&&r.freq===0).map(r=>{
       const others=byProduct.get(r.pid).rows.filter(x=>x.wid!==r.wid&&x.freq>0).sort(alternate);
       const dest=others[0];
       return {...r,others,dest:dest?.wh??null,destFreq:dest?.freq??null,destDate:dest?.date??null};
     });
    }

    const makeCol=(key,label,width,right=false)=>({key,label,width,right});
    const numberCol=(k,l,w)=>makeCol(k,l,w,true);
    const orderCol=makeCol('index','#',4);
    const inventoryViews = {
        prod: {
            id: 'prod', title: 'Consolidado por producto', sort: 'stock',
            cols: [
                orderCol, makeCol('name', 'Producto', 28), numberCol('stock', 'Stock', 10),
                numberCol('income', 'Ingresos', 10), numberCol('sales', 'Ventas', 10),
                numberCol('freq', 'Frecuencia', 11), numberCol('places', 'Bodegas', 9),
                numberCol('days', 'Días', 6), numberCol('date', 'Último mov.', 12),
            ],
        },
        rank: {
            id: 'rank', title: 'Detalle por bodega', sort: 'freq',
            cols: [
                orderCol, makeCol('name', 'Producto', 21), makeCol('wh', 'Bodega', 12),
                makeCol('brand', 'Marca / Proveedor', 12), numberCol('stock', 'Stock', 8),
                numberCol('income', 'Ingresos', 8.5), numberCol('sales', 'Ventas', 8.5),
                numberCol('freq', 'Frecuencia', 10), numberCol('days', 'Días', 5),
                numberCol('date', 'Último mov.', 11),
            ],
        },
    };
    const grids = {
        inventory: {...(preferences.inventoryMode === 'rank' ? inventoryViews.rank : inventoryViews.prod)},
        wh:{id:'wh',title:'Movimiento por Bodega',sort:'stock',cols:[orderCol,makeCol('wh','Bodega',27),numberCol('stock','Stock · % del total',20),numberCol('freq','Movimientos · % del total',22),numberCol('income','Ingresos',16),numberCol('places','SKU',11)]},
        idle:{id:'idle',title:'Productos sin movimientos',sort:'stock',cols:[orderCol,makeCol('name','Producto',26),makeCol('wh','Bodega de origen',16),numberCol('stock','Stock',9),makeCol('dest','Otra bodega con actividad',20),numberCol('destFreq','Frecuencia',11),numberCol('destDate','Último mov.',14)]}
    };

    function setupGrid(g) {
        const sort = preferences[g.id];
        if (sort) g.sort = sort.key;
        g.dir = sort ? sort.dir : -1;
        g.open = null;
     g.host.innerHTML=`<div class="mobile-select"><label for="as23-sort-${g.id}">Ordenar por</label><select id="as23-sort-${g.id}" data-sort-select="${g.id}">${g.cols.slice(1).map(c=>`<option value="${c.key}">${c.label}</option>`).join('')}</select><button type="button" class="iconbutton" data-dir="${g.id}" aria-label="Invertir el orden"></button></div><div class="gridbox" tabindex="0" role="region" aria-label="${g.title}"><table class="mainTable ${g.id}" aria-label="${g.title}"><colgroup>${g.cols.map(c=>`<col style="width:${c.width}%">`).join('')}</colgroup><thead></thead><tbody></tbody></table></div><div class="gridfoot"></div>`;
     g.box=g.host.querySelector('.gridbox');g.body=g.host.querySelector('tbody');g.head=g.host.querySelector('thead');
     g.foot=g.host.querySelector('.gridfoot');g.select=g.host.querySelector('select');g.reverse=g.host.querySelector('[data-dir]');
        g.box.onscroll = () => {
            if (g.box.scrollHeight - g.box.scrollTop - g.box.clientHeight < 110 && g.shown < g.data.length) {
                more(g);
            }
        };
        g.select.onchange = () => changeOrder(g, g.select.value);
        g.reverse.onclick = () => changeOrder(g, g.sort, true);
    }

    function renderInventory() {
        const g = grids.inventory;
        const consolidated = g.id === 'prod';
        const count = consolidated ? byProduct.size : visible.length;
        const unit = consolidated ? (count === 1 ? 'producto' : 'productos')
                                  : (count === 1 ? 'registro' : 'registros');
        $('#as23-inventorycount').textContent = n(count) + ' ' + unit;
        for (const button of $$('[data-inventory]')) {
            button.setAttribute('aria-pressed', String(button.dataset.inventory === g.id));
        }
        bind(g, consolidated ? [...byProduct.values()] : visible);
    }

    function selectInventory(view) {
        const g = grids.inventory;
        if (view === g.id || !Object.prototype.hasOwnProperty.call(inventoryViews, view)) return;
        preferences.inventoryMode = view;
        Object.assign(g, inventoryViews[view]);
        setupGrid(g);
        if (debounce) applyFilters();
        else renderInventory();
        updateNav();
    }

    function sortGrid(g){
     const k=g.sort;
     g.data.sort((a,b)=>{
       if(a[k]==null||b[k]==null){if(a[k]!=null)return -1;if(b[k]!=null)return 1}
       else{
        const d=typeof a[k]==='number'?a[k]-b[k]:compareStr(a[k],b[k]);
        if(d)return d*g.dir;
       }
       if(g.id==='rank'&&k==='freq')return (b.income??-Infinity)-(a.income??-Infinity)||a.id-b.id;
       return compareStr(a.code||a.wh,b.code||b.wh)||compareStr(a.wh||'',b.wh||'')||a.id-b.id;
     });
    }

    function changeOrder(g,k,flip=false){
     g.dir=(flip||g.sort===k)?-g.dir:(['name','wh','brand','dest'].includes(k)?1:-1);
     g.sort=k;preferences[g.id]={key:k,dir:g.dir};redraw(g);
    }

    function meter(v,max,k,share=null){
     if(v==null)return '<span class="missing">Sin dato</span>';
     const percent=Math.max(0,Math.min(100,max>0?v*100/max:0));
     return `<div class="meter ${k}"><span class="ab"><strong>${n(v)}</strong>${share==null?'':`<small>${pct(v,share)}</small>`}</span><span class="track" aria-hidden="true"><i class="${v>0?'positive':''}" style="width:${percent.toFixed(4)}%"></i></span></div>`;
    }

    function dateCell(date,days,empty='Sin fecha'){
     if(!date)return `<span class="missing">${empty}</span>`;
     return `<span class="date${days>365?' old':''}" title="${days==null?'':n(days)+' días desde el último movimiento'}">${fmtDate(date)}</span>`;
    }

    function cell(g,r,k,idx){
     const opened=g.open===r.id;
     switch(k){
     case 'index':return `<span class="index ${idx<3?'lead':''}">${String(idx+1).padStart(2,'0')}</span>`;
     case 'name':return `<button type="button" class="item" data-detail="${r.id}" aria-expanded="${opened}" aria-label="${opened?'Cerrar':'Ver'} distribución de ${e(r.name)}">${ic('right',16,'caret')}<span><b title="${e(r.name)}">${e(r.name)}</b><span class="sku sub" title="${e(r.code+' · '+r.line)}">${e(r.code)} · ${e(r.line)}</span></span></button>`;
     case 'wh':
        if(g.id==='wh')return `<button type="button" class="textlink" data-warehouse="${r.wid}" title="Filtrar por ${e(r.wh)}"><span>${e(r.wh)}<span class="sub">${e(r.wcode)}</span></span>${ic('filter',14)}</button>`;
        return `<span class="celltitle" title="${e(r.wh)}">${e(r.wh)}</span><span class="sub">${e(r.wcode)}</span>`;
     case 'brand':return `<span class="celltitle">${e(r.brand)}</span><span class="sub" title="${e(r.supplier)}">${e(r.supplier)}</span>`;
     case 'date':return dateCell(r.date,r.days);
     case 'days':return r.date?`<span class="days${r.days>365?' old':''}">${n(r.days)}</span>`:'<span class="missing">—</span>';
     case 'dest':return r.dest?`<span class="celltitle">${e(r.dest)}</span><span class="sub">Stock ${n(r.others[0].stock)}${r.others.length>1?' · +'+(r.others.length-1)+' más':''}</span>`:'<span class="missing">Sin otra bodega activa</span>';
     case 'destDate':return dateCell(r.destDate,r.others[0]?.days,'—');
     case 'destFreq':return r.dest?meter(r[k],g.max[k],'freq'):'<span class="missing">—</span>';
     default:return meter(r[k],g.max[k],k,g.id==='wh'&&['stock','freq'].includes(k)?totals[k]:null);
     }
    }

    function line(g,r,idx){
     const classes={index:'num',name:'principal',wh:g.id==='wh'?'principal':'place',brand:'vendor'};
     return `<tr data-id="${r.id}" class="${g.open===r.id?'active':''}">${g.cols.map(c=>`<td class="${classes[c.key]||''} ${c.right?'right':''} k-${c.key}"><span class="mobile-label">${c.label}</span>${cell(g,r,c.key,idx)}</td>`).join('')}</tr>`;
    }

    function details(g,r){
     const p=byProduct.get(r.pid), rowOrder=g.id==='idle'?
       (a,b)=>Number(b.id===r.id)-Number(a.id===r.id)||alternate(a,b):
       (a,b)=>b.stock-a.stock||alternate(a,b);
     const rows=[...p.rows].sort(rowOrder);
     const largest=p.rows.reduce((x,y)=>y.stock>x.stock?y:x);
     let snippet='';
     if(g.id==='idle'){
        const dest=r.others[0];
        snippet=dest?`<strong>${e(r.wh)}</strong> tiene ${n(r.stock)} uds. y frecuencia cero. En <strong>${e(dest.wh)}</strong> ${dest.freq===1?'se registró 1 movimiento':'se registraron '+n(dest.freq)+' movimientos'}${dest.date?', el último el '+fmtDate(dest.date):''}.`:'Este SKU no registra movimientos en ninguna otra bodega de la selección.';
     }else if(p.stock>0&&largest.stock>0){
        snippet=`<strong>${e(largest.wh)}</strong> concentra ${n(largest.stock)} de ${n(p.stock)} uds. (${pct(largest.stock,p.stock)}). ${largest.date?'Último movimiento en esa bodega el <strong>'+fmtDate(largest.date)+'</strong>.':'Sin fecha de movimiento en esa bodega.'}`;
     }
     const source=g.id==='idle';
     const detailList=rows.map(x=>`<tr class="${r.id===x.id&&g.id!=='prod'?'mark':''}"><td>${e(x.wh)} <small>· ${e(x.wcode)}</small>${g.id!=='prod'&&x.id===r.id?`<span class="origin">${source?'Origen':'Selección'}</span>`:''}</td><td class="right">${n(x.stock)}</td><td class="right">${pct(x.stock,p.stock)}</td><td class="right">${x.income==null?'Sin dato':n(x.income)}</td><td class="right">${x.sales==null?'Sin dato':n(x.sales)}</td><td class="right">${n(x.freq)}</td><td class="right">${dateCell(x.date,x.days)}</td></tr>`).join('');
     return `<tr class="detailrow"><td colspan="${g.cols.length}"><div class="detail"><div class="detailhead"><div><b>Distribución por bodega · ${n(p.places)} ${p.places===1?'ubicación':'ubicaciones'}</b><p>${e(p.code)} · ${e(p.brand)} · ${e(p.line)} · ${e(p.supplier)}</p></div><button type="button" class="iconbutton" data-close-detail aria-label="Cerrar detalle">${ic('close')}</button></div>${snippet?`<div class="snippet">${snippet}</div>`:''}<div class="breakdown" tabindex="0" aria-label="Existencias del producto por bodega"><table><thead><tr><th>Bodega</th><th class="right">Stock</th><th class="right stock-share" title="Porcentaje del stock de este producto en la bodega, sobre el total de las bodegas seleccionadas">% de distribución del stock</th><th class="right">Ingresos</th><th class="right">Ventas</th><th class="right">Frecuencia</th><th class="right">Último mov.</th></tr></thead><tbody>${detailList}</tbody></table></div></div></td></tr>`;
    }

    function closeDetail(g,focus=false){
     const prev=g.body.querySelector('tr.active');
     prev?.classList.remove('active');const btn=prev?.querySelector('.item');
     btn?.setAttribute('aria-expanded','false');
     if(btn)btn.setAttribute('aria-label','Ver distribución de '+btn.querySelector('b').textContent);
     if(focus)btn?.focus({preventScroll:true});
     g.body.querySelector('.detailrow')?.remove();g.open=null;
    }

    function toggleDetail(g,tr){
     const id=Number(tr.dataset.id),same=id===g.open;
     closeDetail(g);
     if(same)return;
     const r=g.data.find(x=>x.id===id);if(!r)return;
     g.open=id;tr.classList.add('active');
     const btn=tr.querySelector('.item');btn.setAttribute('aria-expanded','true');btn.setAttribute('aria-label','Cerrar distribución de '+r.name);
     tr.insertAdjacentHTML('afterend',details(g,r));
     const box=g.box.getBoundingClientRect(),line=tr.getBoundingClientRect();
     const stick=g.head.getBoundingClientRect().height;
     if(line.bottom+215>box.bottom||line.top<box.top+stick)g.box.scrollTop+=line.top-box.top-stick;
     const bounds = root.getBoundingClientRect();
     if (box.top < bounds.top + $('.top').offsetHeight || box.top > bounds.bottom - 270) jump(g.box);
    }

    function more(g){
     const end=Math.min(g.data.length,g.shown+50);
     let frag='';
     for(let i=g.shown;i<end;i++)frag+=line(g,g.data[i],i);
     g.body.insertAdjacentHTML('beforeend',frag);
     g.shown=end;
     g.foot.innerHTML=`<span>${n(end)} de ${n(g.data.length)} ${g.id==='wh'?'bodegas':g.id==='prod'?'productos':'registros'}</span>${end<g.data.length?`<button type="button" class="link" data-more="${g.id}">Mostrar más ${ic('chevron',15)}</button>`:'<span class="done">Todos los registros</span>'}`;
    }

    function redraw(g){
     g.open=null;g.shown=0;sortGrid(g);
     g.select.value=g.sort;g.reverse.innerHTML=ic(g.dir===1?'up':'arrow');
     g.head.innerHTML=`<tr>${g.cols.map(c=>{
       const key=c.key,active=key===g.sort;
       return `<th scope="col" class="${key==='index'?'num':c.right?'right':''}" ${active?'aria-sort="'+(g.dir===1?'ascending':'descending')+'"':''}>${key==='index'?'#':`<button type="button" data-sort="${key}" title="Ordenar por ${c.label}">${c.label}${ic(active?g.dir===1?'up':'arrow':'sort',14)}</button>`}</th>`;
     }).join('')}</tr>`;
     g.box.scrollTop=0;g.body.innerHTML='';g.foot.hidden=!g.data.length;
     if(!g.data.length){
        const text=g.id==='idle'?'No hay productos sin movimientos para esta selección.':'Sin resultados para estos filtros.';
        g.body.innerHTML=`<tr class="nodata"><td colspan="${g.cols.length}" class="empty"><p>${text}</p><button type="button" class="link" data-reset>Limpiar filtros</button></td></tr>`;
     }else more(g);
    }

    function bind(g,data){
     g.data=[...data];g.max={};
     for(const c of g.cols)if(['stock','income','sales','freq','places','destFreq'].includes(c.key))g.max[c.key]=data.reduce((m,r)=>Math.max(m,r[c.key]||0),0);
     redraw(g);
    }

    // Todas las filas visibles ya están restringidas por el servidor y por los
    // filtros generales. El límite de 50 filas solo se aplica a las tablas.
    let chartMetric = preferences.lineMetric === 'sales' ? 'sales' : 'freq';
    const chart = $('#as25-line-chart');
    function renderLines() {
        const byLine = new Map();
        for (const row of visible) {
            if (!byLine.has(row.line)) byLine.set(row.line, seed({name: row.line}));
            add(byLine.get(row.line), row);
        }
        const key = chartMetric;
        const groups = Array.from(byLine.values(), finish).sort((a,b) =>
            (b[key] ?? -Infinity) - (a[key] ?? -Infinity) || compareStr(a.name,b.name));
        const total = totals[key];
        const max = Math.max(0, groups[0]?.[key] || 0);
        const label = key === 'freq' ? 'Movimientos' : 'Ventas en unidades';
        $('#as25-line-count').textContent = n(groups.length) + (groups.length === 1 ? ' línea' : ' líneas');
        for (const btn of $$('[data-line-metric]')) {
            btn.setAttribute('aria-pressed', String(btn.dataset.lineMetric === key));
        }
        const summary = $('#as25-sales-status');
        summary.hidden = !totals.missingSales;
        summary.textContent = !totals.missingSales ? '' : totals.sales === null
            ? 'Ventas sin informar. Actualice los datos de getstockmov para consultar las ventas.'
            : 'Ventas parciales. Faltan datos en ' + n(totals.missingSales) + ' de ' + n(visible.length) + ' registros.';
        if (!groups.length) {
            chart.innerHTML = '<div class="empty">Sin líneas para estos filtros.</div>';
            return;
        }
        const bars = groups.map((item) => {
            const value = item[key];
            const width = max > 0 && value > 0 ? value * 100 / max : 0;
            const formatted = value == null ? 'Sin dato' : n(value);
            const share = pct(value, total);
            const partial = key === 'sales' && item.missingSales && value != null;
            return `<button type="button" class="as-line-row" data-line-name="${e(item.name)}"
                title="${e(item.name)} · ${label} · ${formatted}${partial?' (parcial)':''}" aria-pressed="${filters.line===item.name}">
                <span class="as-line-label">${e(item.name)}</span>
                <span class="as-line-track" aria-hidden="true"><i style="width:${width.toFixed(6)}%"></i></span>
                <strong>${formatted}${partial?' *':''}</strong><span class="as-line-percent">${share}</span>
            </button>`;
        }).join('');
        chart.innerHTML = `<div class="as-line-summary">
            <span>${label} <b>${total == null ? 'Sin dato' : n(total)}</b></span>
            <span>${filters.line ? '<button type="button" class="link" data-unpick="line">Ver todas las líneas</button>' : 'Participación en el total filtrado'}</span>
        </div><div class="as-line-list" data-measure="${key}" tabindex="0" role="group" aria-label="${label} por línea">${bars}</div>`;
    }

    function renderIdle(){
     const active=idle.filter(r=>r.dest), others=idle.length-active.length;
     const entries=mode==='all'?idle:mode==='active'?active:idle.filter(x=>!x.dest);
     const units=entries.reduce((s,r)=>s+Math.round(r.stock*100),0)/100;
     const skuCount=uniq(entries,'pid'), whCount=uniq(entries,'wid');
     const stats=[[units,units===1?'unidad':'unidades'],[skuCount,skuCount===1?'SKU':'SKU distintos'],[whCount,whCount===1?'bodega de origen':'bodegas de origen']];
     $('#as23-idlecount').textContent=n(entries.length)+' '+(entries.length===1?'ítem':'ítems');
     $('#as23-idleinfo').innerHTML=stats.map(([v,label])=>`<span class="stat"><strong>${n(v)}</strong>${label}</span>`).join('');
     $('#as23-segment').innerHTML=[['all','Todos',idle.length],['active','Con actividad en otra bodega',active.length],['none','Sin actividad en otra bodega',others]].map(([id,label,count])=>`<button type="button" data-mode="${id}" aria-pressed="${id===mode}">${label} <b>${n(count)}</b></button>`).join('');
     bind(grids.idle,entries);
    }

    function applyFilters(){
     clearTimeout(debounce);debounce=0;
     filters.q=$('#as23-search').value;
     compute();syncFilters();mode='all';
     $('#as23-context').innerHTML=`<span>${ic('warehouse',15)} ${n(byPlace.size)} ${byPlace.size===1?'bodega':'bodegas'}</span><i></i><span>${n(byProduct.size)} SKU</span>${totals.date?`<i></i><span>${ic('calendar',15)} Último movimiento ${fmtDate(totals.date)}</span>`:''}`;
     $('#as23-whcount').textContent=n(byPlace.size)+' '+(byPlace.size===1?'bodega':'bodegas');
     $('#as23-csv').disabled=!visible.length;
     renderInventory();
     renderLines();
     bind(grids.wh,[...byPlace.values()]);
     $('#as23-kpis').innerHTML=[['cube','','Productos únicos',n(byProduct.size)],['line','aqua','Stock total',n(totals.stock)],['down','blue','Ingresos en unidades',totals.income==null?'Sin dato':n(totals.income)],['rank','sales','Ventas en unidades',totals.sales==null?'Sin dato':n(totals.sales)]].map(([i,cl,label,num])=>`<div class="tile"><div class="stockbadge ${cl}">${ic(i,23)}</div><div><small>${label}</small><strong>${num}</strong></div></div>`).join('');
     renderIdle();
    }

    function resetAll(){
     filters=emptyFilters();$('#as23-search').value='';closePicker();applyFilters();
    }

    function csvContent(){
     const cols=[['stock','Stock'],['code','producto'],['name','nProducto'],['wcode','Bodega'],['wh','nBodega'],['line','nLinea'],['brand','Marca'],['supplier','Proveedor'],['date','Fecha'],['days','Dias'],['income','Ingresos'],['freq','Frecuencia'],['sales','Ventas']];
     function quote(x){let v=String(x??'');if(typeof x==='string'&&/^[=+@\t\r-]/.test(v))v="'"+v;return '"'+v.replaceAll('"','""')+'"'}
     const inventory = grids.inventory;
     const records = inventory.id === 'prod' ? inventory.data.flatMap(product => product.rows) : inventory.data;
     return '\ufeff'+[cols.map(c=>quote(c[1])).join(';'),...records.map(row=>cols.map(([k])=>quote(row[k])).join(';'))].join('\r\n');
    }

    function download(){
     if(debounce)applyFilters();
     if(!visible.length)return;
     const link=document.createElement('a');
     const url=URL.createObjectURL(new Blob([csvContent()],{type:'text/csv;charset=utf-8'}));
     link.href=url;link.download='Analisis_stock_'+new Date().toISOString().slice(0,10)+'.csv';
     root.appendChild(link);link.click();link.remove();
     setTimeout(()=>URL.revokeObjectURL(url),3000);
     showToast('Exportación CSV · '+n(visible.length)+' registros');
    }
    let toastTime;
    function showToast(text){clearTimeout(toastTime);const toast=$('#as23-toast');toast.textContent=text;toast.hidden=false;toastTime=setTimeout(()=>toast.hidden=true,3000)}

    function jump(target) {
        const destination = target.getBoundingClientRect().top - root.getBoundingClientRect().top;
        root.scrollTop += destination - $('.top').offsetHeight - 14;
        updateNav();
    }

    function openWide(button){
     const panel=button.closest('.panel');
     const wide=panel.classList.toggle('full');
     button.innerHTML=ic(wide?'collapse':'expand');button.title=wide?'Reducir panel':'Ampliar panel';
     button.setAttribute('aria-label',button.title);button.setAttribute('aria-pressed',String(wide));
     jump(panel);
    }
    $('#as23-search').oninput=()=>{clearTimeout(debounce);$('#as23-clearSearch').hidden=!$('#as23-search').value;debounce=setTimeout(applyFilters,180)};
    $('#as23-search').onkeydown=event=>{if(event.key==='Enter')applyFilters()};
    $('#as23-clearSearch').onclick=()=>{$('#as23-search').value='';applyFilters();$('#as23-search').focus()};
    $('#as23-csv').onclick=download;
    $('#as23-reset').onclick=resetAll;
    $('#as23-backtop').onclick=()=>root.scrollTo(0,0);
    $('#as23-help').onclick=()=>$('#as23-guide').showModal();
    $('#as23-closehelp').onclick=()=>$('#as23-guide').close();
    $('#as23-guide').onclick=event=>{if(event.target===$('#as23-guide'))$('#as23-guide').close()};
    for (const [key, g] of Object.entries(grids)) {
     g.host = $('#as23-' + key + '-host');
     setupGrid(g);
     g.host.addEventListener('click',event=>{
       const b=event.target.closest('button');
       if(b?.hasAttribute('data-sort')){changeOrder(g,b.dataset.sort);return}
       if(b?.hasAttribute('data-reset')){resetAll();return}
       if(b?.hasAttribute('data-close-detail')){closeDetail(g,true);return}
       if(b?.hasAttribute('data-more')){more(g);return}
       if(b?.hasAttribute('data-warehouse')){
          const w=Number(b.dataset.warehouse);
          filters.wh=new Set([w]);applyFilters();root.scrollTo(0,0);showToast('Bodega seleccionada · '+places[w].wh);return;
       }
       const tr=event.target.closest('tr[data-id]');
       if(tr&&g.id!=='wh'&&!window.getSelection()?.toString())toggleDetail(g,tr);
     }, {signal});
    }
    root.addEventListener('click',event=>{
     const b=event.target.closest('button');
     if(b?.hasAttribute('data-pick')){openPicker(b.dataset.pick);return}
     if(picker&&!event.composedPath().includes(picker.el))closePicker();
     if(!b)return;
     if(b.hasAttribute('data-unpick')){
       if(b.dataset.wid!=null)filters.wh.delete(Number(b.dataset.wid));
       else if(b.dataset.unpick==='wh')filters.wh.clear();
       else filters[b.dataset.unpick]='';
       applyFilters();
     }
     if (b.hasAttribute('data-line-metric')) {
       preferences.lineMetric = chartMetric = b.dataset.lineMetric;
       if (debounce) applyFilters();
       else renderLines();
       updateNav();
     }
     if (b.hasAttribute('data-line-name')) {
       filters.line = filters.line === b.dataset.lineName ? '' : b.dataset.lineName;
       applyFilters();
       jump($('#as23-inventario'));
     }
     if(b.hasAttribute('data-inventory'))selectInventory(b.dataset.inventory);
     if(b.hasAttribute('data-mode')){mode=b.dataset.mode;renderIdle();updateNav()}
     if(b.hasAttribute('data-expand'))openWide(b);
    }, {signal});
    document.addEventListener('click', event => {
        if (picker && !event.composedPath().includes(root)) closePicker();
    }, {signal});
    document.addEventListener('keydown',ev=>{
     if(ev.key!=='Escape'||$('#as23-guide').open)return;
     if(picker)closePicker(true);
     else for(const g of Object.values(grids))if(g.open!=null)closeDetail(g);
    }, {signal});

    const anchors = $$('.section-nav [data-anchor]');
    for (const button of anchors) {
        button.addEventListener('click', () => jump($('#' + button.dataset.anchor)), {signal});
    }

    function updateNav() {
        let active = anchors[0];
        const top = root.getBoundingClientRect().top;
        const threshold = top + $('.top').offsetHeight + 55;
        for (const button of anchors) {
            if ($('#' + button.dataset.anchor).getBoundingClientRect().top <= threshold) active = button;
        }
        const last = anchors[anchors.length - 1];
        if (root.scrollTop > 0 && (root.clientHeight + root.scrollTop >= root.scrollHeight - 6 ||
                $('#' + last.dataset.anchor).getBoundingClientRect().top < top + root.clientHeight * 0.44)) {
            active = last;
        }
        for (const button of anchors) {
            button.classList.toggle('current', button === active);
            if (button === active) button.setAttribute('aria-current', 'location');
            else button.removeAttribute('aria-current');
        }
    }
    root.addEventListener('scroll', updateNav, {passive:true, signal});
    window.addEventListener('resize', () => {
        if (picker && document.activeElement?.tagName !== 'INPUT') closePicker();
        updateNav();
    }, {signal});
    applyFilters();
    updateNav();
    return () => {
        controller.abort();
        clearTimeout(debounce);
        clearTimeout(toastTime);
        closePicker();
        const guide = $('#as23-guide');
        if (guide?.open) guide.close();
    };
}
