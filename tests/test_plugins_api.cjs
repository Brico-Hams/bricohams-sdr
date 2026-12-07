const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const DIR = path.join(__dirname, '../files/htdocs/plugins/receiver');
const src = n => fs.readFileSync(path.join(DIR, n, n + '.js'), 'utf8');

// 1) bricohams: se ejecuta contra una API nativa mínima falsa
const botones = [], secciones = [], aperturas = [], fijos = [], body = [];
const nodo = () => ({ children: [], style: {}, classList: { contains: () => false },
    appendChild(c) { this.children.push(c); return c; }, addEventListener() {},
    setAttribute(k, v) { this[k] = v; } });
const context = {
    Plugins: {
        bricohams: {},
        addButton(id, titulo, handler) { const b = nodo(); botones.push({ id, titulo, handler }); return b; },
        addSection(id, titulo) { secciones.push({ id, titulo }); return nodo(); },
        addWindow() { throw new Error('bricohams no abre ventanas'); }
    },
    window: {
        bricohams_config: { telegram: 'https://t.me/bricohams' },
        BricoHamsTheme: { get: () => 'system', set() {} },
        open: (...a) => aperturas.push(a)
    },
    document: {
        head: { appendChild() {} },
        body: { appendChild(e) { body.push(e); } },
        getElementById: () => null,
        createElement: nodo
    },
    $: () => ({ first: () => ({ length: 0 }) })
};
vm.runInNewContext(src('bricohams'), context);
context.Plugins.bricohams.init();
assert.deepEqual(botones.map(b => b.id), ['bricohams-tg', 'bricohams-gh']);
assert.deepEqual(secciones.map(s => s.id), ['bricohams']);
assert.equal(body.length, 0, 'con API nativa no queda nada suelto en body');
botones[0].handler();
botones[1].handler();
assert.deepEqual(aperturas.map(a => [a[0], a[1], a[2]]),
    [['https://t.me/bricohams', '_blank', 'noopener'], ['https://github.com/Brico-Hams/bricohams-sdr', '_blank', 'noopener']]);

// 2) resto de plugins migrados: usan addButton / addWindow con los ids esperados
const esperado = {
    solar: ["Plugins.addButton('solar'", "Plugins.addWindow(id", "crearVentana('solar'"],
    meteo: ["Plugins.addButton('meteo'", "Plugins.addWindow(id", "crearVentana('meteo'"],
    camara: ["Plugins.addButton('camara'", "Plugins.addWindow('camara'"],
    dvficha: ["Plugins.addWindow('dvficha'"],
    visitas: ["Plugins.addWindow('visitas'"]
};
for (const n of ['solar', 'meteo', 'camara', 'audio_cadena', 'visitas']) {
    assert.ok(!src(n).includes("'click touchend'"), n + ': el cierre usa un solo evento');
}
assert.ok(src('bricohams').includes('#openwebrx-panel-plugins:not(:empty)'), 'CSS móvil solo con plugins');
for (const [n, frags] of Object.entries(esperado)) {
    const s = src(n);
    for (const frag of frags) assert.ok(s.includes(frag), n + ' debe contener ' + frag);
}
const cadena = src('audio_cadena');
assert.ok(cadena.includes('Plugins.addButton(') && cadena.includes('Plugins.addWindow(nid'), 'audio_cadena usa la API nativa');
assert.ok(src('filtro_audio').includes("C.ui.ventana('bh-filtro'") && src('filtro_audio').includes("C.ui.boton('bh-filtro-button'"));
assert.ok(src('dsp_audio').includes("C.ui.ventana('bh-dsp'") && src('dsp_audio').includes("C.ui.boton('bh-dsp-button'"));

// 2b) audio_cadena (base de filtro_audio y dsp_audio) contra un Plugins y un $ falsos: botón y ventana nativos
{
    const store = { 'bh-filtro_pos': '[1,2]' }, removidos = [], cierres = [], atributos = {}, ventanas = [], toggles = [];
    const nodoJq = (sel) => {
        const o = {
            sel, length: 1,
            addClass() { return o; }, append() { return o; }, appendTo() { return o; }, text() { return o; }, on(ev, fn) { if (sel === 'cierre') cierres.push({ ev, fn }); return o; },
            attr(a, v) { Object.assign(atributos, typeof a === 'object' ? a : { [a]: v }); return o; },
            find(s) { return nodoJq(/close/.test(s) ? 'cierre' : s); }
        };
        return o;
    };
    const ctx = {
        Plugins: {
            audio_cadena: {},
            addButton: (id) => ({ id }),
            addWindow: (id) => { ventanas.push(id); return {}; },
            toggleWindow: (id, on) => toggles.push([id, on])
        },
        window: { localStorage: { removeItem: k => { removidos.push(k); delete store[k]; }, getItem: k => store[k] ?? null, setItem() {} } },
        document: { createElement: nodo },
        setTimeout: fn => fn(),
        $: nodoJq
    };
    ctx.$.fn = {};
    vm.runInNewContext(src('audio_cadena'), ctx);
    const ui = ctx.Plugins.audio_cadena.ui;
    ui.boton('bh-filtro-button', 'FILTRO', '', 'titulo', () => {});
    assert.equal(atributos['data-bh-id'], 'bh-filtro-button', 'el botón nativo conserva un data-id estable');
    let cambios = 0;
    const v = ui.ventana('bh-filtro', 'FILTRO', [1, 1]);
    v.alCambiar = () => cambios++;
    assert.deepEqual(ventanas, ['filtro']);
    assert.ok(removidos.includes('bh-filtro_pos') && !('bh-filtro_pos' in store), 'borra la posición antigua');
    assert.deepEqual(cierres.map(c => c.ev), ['click'], 'el cierre escucha un solo evento');
    cierres[0].fn();
    assert.equal(cambios, 1, 'cerrar avisa una vez');
    v.abrir(true);
    assert.deepEqual(toggles, [['filtro', true]]);
}

// 3) ningún lanzador propio con position:fixed (el aviso de identificacion y la píldora de visitas quedan fuera)
for (const n of ['solar', 'meteo', 'camara', 'dvficha', 'bricohams', 'audio_cadena', 'filtro_audio', 'dsp_audio']) {
    assert.ok(!/position:\s*fixed/.test(src(n)), n + ' no debe usar position:fixed');
}
console.log('Native plugins API regression: PASS');
