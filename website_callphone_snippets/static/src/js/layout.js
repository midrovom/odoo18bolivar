/** @odoo-module **/

// Event delegation also supports headers cloned by Odoo's sticky navigation.
function setupCallphone() {
    const root = document.getElementById('wrapwrap');
    if (!root) return;
    const anchors = {s_cp_hero:'cp-inicio',s_cp_services:'cp-soluciones',s_cp_process:'cp-proceso',s_cp_resources:'cp-recursos',s_cp_faq:'cp-preguntas',s_cp_licenses:'cp-licencias'};
    for (const [name,id] of Object.entries(anchors)) {
        const section = root.querySelector('.'+name);
        if (section && !section.id && !document.getElementById(id)) section.id = id;
    }
    // Keep previously saved Callphone layouts and snippets informational too.
    // Never change links in other themes, pages or the Odoo backend.
    root.querySelectorAll('.cp-site-header a[href], .cp-site-footer a[href], .cp-block[data-snippet^="s_cp_"] a[href]').forEach(a => {
        const href = a.getAttribute('href').trim();
        if (a.closest('.cp-site-header, .cp-site-footer')) {
            if (href === '/') a.setAttribute('href', '#cp-inicio');
            else if (/^\/#cp-[\w-]+$/.test(href)) a.setAttribute('href', href.slice(1));
        }
        const target = a.getAttribute('href');
        if (!target.startsWith('#')) a.classList.add('cp-duplicate-access');
    });
    const header = root.querySelector('#cp-site-header');
    const initialBootstrapTheme = root.getAttribute('data-bs-theme');
    if (!header && !root.querySelector('#cp-site-footer')) return;
    const key = 'callphone.appearance.' + (header?.dataset.cpWebsite || document.documentElement.dataset.websiteId || 'default');
    let dark = false;
    try { dark = localStorage.getItem(key) === 'dark'; } catch (_) {}
    function editing() { return document.body.classList.contains('editor_enable') || document.documentElement.classList.contains('editor_enable') || document.body.classList.contains('o_website_editor'); }
    function apply(value) {
        dark = value;
        root.classList.toggle('cp-dark',dark);
        if (dark) root.setAttribute('data-bs-theme','dark');
        else if (initialBootstrapTheme !== null) root.setAttribute('data-bs-theme',initialBootstrapTheme);
        else root.removeAttribute('data-bs-theme');
        root.querySelectorAll('.cp-theme-toggle').forEach(toggle => {
            toggle.setAttribute('aria-pressed',String(dark));
            const label = dark ? 'Activar modo claro' : 'Activar modo oscuro';
            toggle.setAttribute('aria-label',label); toggle.title = label;
        });
    }
    if (header && !editing()) apply(dark);
    // Keep separate tabs of this website in sync; never activate a native header.
    window.addEventListener('storage', e => {
        if (header && e.key === key && !editing()) apply(e.newValue === 'dark');
    });
    function closePanels() {
        root.querySelectorAll('.cp-site-nav.cp-open').forEach(n=>n.classList.remove('cp-open'));
        root.querySelectorAll('.cp-notify-panel').forEach(n=>n.hidden=true);
        root.querySelectorAll('.cp-menu-toggle,.cp-notify-toggle').forEach(n=>n.setAttribute('aria-expanded','false'));
    }
    root.addEventListener('click',e=>{
        if (editing()) return;
        const button=e.target.closest('button');
        const localHeader=e.target.closest('.cp-site-header');
        if (button?.matches('.cp-theme-toggle') && localHeader) {
            apply(!dark); try {localStorage.setItem(key,dark?'dark':'light');} catch (_) {} return;
        }
        if (button?.matches('.cp-menu-toggle') && localHeader) {
            const nav=localHeader.querySelector('.cp-site-nav');const open=!nav.classList.contains('cp-open');closePanels();nav.classList.toggle('cp-open',open);button.setAttribute('aria-expanded',String(open));return;
        }
        if (button?.matches('.cp-notify-toggle') && localHeader) {
            const panel=localHeader.querySelector('.cp-notify-panel');const open=panel.hidden;closePanels();panel.hidden=!open;button.setAttribute('aria-expanded',String(open));return;
        }
        if (button?.matches('.cp-scroll-top') && button.closest('.cp-site-footer')) {
            window.scrollTo({top:0,behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});root.scrollTo({top:0});return;
        }
        const link = e.target.closest('.cp-site-header a[href], .cp-site-footer a[href], .cp-block[data-snippet^="s_cp_"] a[href]');
        if (link) {
            const href = link.getAttribute('href');
            if (!href.startsWith('#') || !document.getElementById(href.slice(1))) e.preventDefault();
        }
        if (!localHeader || e.target.closest('a')) closePanels();
    });
    document.addEventListener('keydown',e=>{if(e.key==='Escape')closePanels();});
    // On a page reached via /#anchor, restore anchor navigation after adding IDs.
    if (location.hash && Object.values(anchors).includes(location.hash.slice(1))) {
        requestAnimationFrame(()=>document.getElementById(location.hash.slice(1))?.scrollIntoView());
    }
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded',setupCallphone,{once:true});
else setupCallphone();
