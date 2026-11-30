// Exercise the actual patch methods with a fake ORM, without an Odoo runtime.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../static/src/dashboard_patch.js'), 'utf8').replace(/^import .*;\s*$/gm, '');
let methods;
new Function('patch', 'DispatchDashboard', 'ConfirmationDialog', source)((proto, extension) => { methods = extension; }, class {}, class {});
const copy = value => JSON.parse(JSON.stringify(value));
const defaults = {source_id: '', snapshot_id: '', city: '', delivery: '', planning_scope: 'transcash', planning_grouping: 'warehouse', warehouse_ids: [], date_from: '2026-11-01', date_to: '2026-11-30'};
let persisted = false;
let favorites = [{id: 3, can_delete: true, name: '3', filters: {...defaults, warehouse_ids: [10, 20], city: 'GUAYAQUIL', date_from: '2025-01-01'}, board_id: 7}, {id: 4, can_delete: false, name: 'Otra vista', filters: {...defaults, warehouse_ids: [30]}, board_id: 8}];
const requests = [];
function component() {
    const c = Object.create(methods);
    Object.assign(c, {state: {filters: copy(defaults), savedFilters: [], selectedFavorite: '', favoriteName: '', appliedFilters: null}, props: {}, requestNumber: 0, preferenceSaveQueue: Promise.resolve(), notification: {add(msg, opts) {if (opts.type === 'danger' || opts.type === 'warning') throw Error(msg);}}});
    c.orm = {async call(model, method, args) {
        assert.equal(model, 'dispatch.dashboard');
        if (method === 'get_default_filters') return copy(defaults);
        if (method === 'get_custom_active_filter_state') return copy(persisted);
        if (method === 'get_data') {requests.push(copy(args)); return {board_id: args[1] || 1};}
        if (method === 'save_custom_active_filter_state') { persisted = {filters: copy(args[0]), board_id: args[1], favorite_id: Number(args[2]) || false}; return true; }
        if (method === 'save_dashboard_filter') {favorites.push({id: 5, can_delete: true, name: args[0], filters: copy(args[1]), board_id: args[2]}); return {id: 5};}
        if (method === 'delete_custom_dashboard_filter') { favorites = favorites.filter(f => f.id !== args[0]); return true; }
        throw Error(method);
    }};
    c.loadSavedFilters = async () => {c.state.savedFilters = copy(favorites);};
    return c;
}
(async () => {
    const c = component();
    await c.initialize();
    assert.equal(c.state.selectedFavorite, '');
    assert.equal(c.isFavoriteSelected(3), false);
    await c.loadFavorite({currentTarget: {value: '3'}});
    assert.equal(c.state.selectedFavorite, '3');
    assert.equal(c.state.favoriteName, '3');
    assert.equal(c.isFavoriteSelected(3), true);
    assert.equal(c.isFavoriteSelected('3'), true);
    assert.equal(c.isFavoriteSelected(4), false);
    assert.deepEqual(requests.at(-1)[0].warehouse_ids, [10, 20]);
    assert.equal(requests.at(-1)[0].city, 'GUAYAQUIL');
    assert.equal(requests.at(-1)[0].date_from, defaults.date_from);
    assert.equal(requests.at(-1)[1], 7);
    assert.equal(persisted.favorite_id, 3);
    const returned = component();
    await returned.initialize();
    assert.equal(returned.state.selectedFavorite, '3');
    assert.equal(returned.state.favoriteName, '3');
    assert.equal(returned.isFavoriteSelected(3), true);
    assert.equal(returned.isFavoriteSelected(4), false);
    assert.deepEqual(returned.state.appliedFilters.warehouse_ids, [10, 20]);
    await returned.load();
    assert.equal(returned.state.selectedFavorite, '3');
    await returned.loadFavorite({currentTarget: {value: '4'}});
    assert.equal(returned.state.selectedFavorite, '4');
    assert.deepEqual(persisted.filters.warehouse_ids, [30]);
    assert.equal(persisted.favorite_id, 4);
    await returned.loadFavorite({currentTarget: {value: ''}});
    assert.equal(returned.state.selectedFavorite, '');
    assert.equal(persisted.favorite_id, false);
    assert.deepEqual(persisted.filters.warehouse_ids, [30]);
    returned.state.favoriteName = 'Nueva';
    await returned.saveFavorite();
    assert.equal(returned.state.selectedFavorite, '5');
    assert.equal(persisted.favorite_id, 5);
    const reopened = component();
    await reopened.initialize();
    assert.equal(reopened.state.selectedFavorite, '5');
    assert.equal(reopened.state.favoriteName, 'Nueva');
    let dialog;
    reopened.favoriteDialog = {add(cls, props) { dialog = props; }};
    assert.equal(reopened.canDeleteFavorite, true);
    const applied = copy(reopened.state.appliedFilters);
    const dataBefore = reopened.state.data;
    const requestCount = requests.length;
    reopened.confirmDeleteFavorite();
    assert.equal(dialog.title, 'Eliminar vista');
    assert.equal(favorites.some(f => f.id === 5), true); // confirmation not yet accepted
    await dialog.confirm();
    assert.equal(reopened.state.selectedFavorite, '');
    assert.equal(reopened.state.favoriteName, '');
    assert.equal(favorites.some(f => f.id === 5), false);
    assert.equal(reopened.state.savedFilters.some(f => f.id === 5), false);
    assert.deepEqual(reopened.state.appliedFilters, applied);
    assert.equal(reopened.state.data, dataBefore);
    assert.equal(requests.length, requestCount);
    assert.equal(persisted.favorite_id, false);
    assert.deepEqual(persisted.filters, applied);
    const afterDeletion = component();
    await afterDeletion.initialize();
    assert.equal(afterDeletion.state.selectedFavorite, '');
    assert.deepEqual(afterDeletion.state.appliedFilters, applied);
    await afterDeletion.loadFavorite({currentTarget: {value: '4'}});
    assert.equal(afterDeletion.canDeleteFavorite, false);
    afterDeletion.favoriteDialog = {add() {throw Error('Shared favorite must not be deletable');}};
    afterDeletion.confirmDeleteFavorite();
    console.log('OK: delete confirmation, ownership, persistence, and no extra dashboard request');
    console.log('OK: selection, application, date preservation, restoration, refresh, switching, clearing and saving');
})().catch(err => {console.error(err); process.exitCode = 1;});
