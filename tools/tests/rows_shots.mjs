// The rows beside the tree and a crew's unit window as the player sees them (run 20261128-025605: an order's row cut to «…встанут в порты в…», a
// grey row that could be cut inside its colour tag, the clip's place an empty black box in the game), at the two scales that matter:
//   ui16    the author's screen: 2560 x 1440 at UI 1.6, the game's root 1600 x 900, a unit 1.6 pixels («Игра», device pixels 1.6)
//   hd      1920 x 1080 at scale 1.0, the root 1920 x 1080, a unit a pixel («Как в игре», res 1920x1080, ui 1, 1:1)
//   node tools/tests/rows_shots.mjs        (a Node with a global WebSocket: C:/Users/dima/AppData/Local/nvm/v25.2.1/node.exe; MTB_PORT / MTB_CDP_PORT)
// Its own server (tools/web_serve.py, port 8779 or MTB_PORT, a copy of web/data/tree_design.json in the temp folder) and a headless Chrome. Each
// state made by the page's own model as tools/tests/ui_dump_export.mjs makes it. Pictures: <scale>_<state>_rows.png (the five rows cut out),
// <scale>_<state>_unit.png (a unit window); rows.json: every row's drawn line and its tooltip.
// -> build/web/shots/rows/
import {readFileSync, writeFileSync, mkdirSync, rmSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {dirname, join} from 'node:path';
import {tmpdir} from 'node:os';
import {launch, startServer, sleep} from './cdp.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const OUT = join(ROOT, 'build/web/shots/rows');
const START = [['points', 50], ['gold', 90000]];
const MID = [['points', 6], ['build', 'airship_hull_3'], ['build', 'beer_hall_1'], ['build', 'infantry_workshop_1'], ['build', 'crew_weapons_1'], ['build', 'mtb_nest_1'],
             ['build', 'engineering_workshop_1'], ['gold', 3000], ['crew', 'rifles', 'quarrellers'], ['order', 'support_radius_1'], ['end_turn'], ['order', 'cargo_hold_1'], ['gold', 1200],
             ['crew', 'rifles', 'pirates']];
const ORDERED = [...START, ['build', 'mtb_guns_2'], ['build', 'mtb_hatches_1'], ['build', 'mtb_nest_1'], ['build', 'tree_n5'], ['build', 'mtb_harpoon_1'],
                 ['crew', 'cannons', 'stock'], ['crew', 'bombs', 'stock'], ['crew', 'cupolas', 'stock'], ['crew', 'harpoon', 'on']];
const LEAVING = [...ORDERED, ['end_turn'], ['crew', 'cannons', 'empty'], ['crew', 'bombs', 'empty'], ['crew', 'cupolas', 'empty'], ['crew', 'harpoon', 'empty']];
// name, the campaign's steps, the view's actions after the load, what to cut: 'rows' or a unit window's component id
const SHOTS = [
    ['closed', [], [], 'rows'],
    ['ordered', ORDERED, [], 'rows'],
    ['pirates', MID, [], 'rows'],
    ['came', [...ORDERED, ['end_turn']], [], 'rows'],
    ['leaving', LEAVING, [], 'rows'],
    ['cupolas_unit', ORDERED, [['click', 'mtb_tab_ship'], ['click', 'mtb_crew_area_cupolas'], ['hover', 'mtb_crew_card_pick_cupolas:stock']], 'crew_pick_info_cupolas_stock'],
    ['cannons_unit', [...START, ['build', 'mtb_guns_2'], ['build', 'crew_weapons_3'], ['build', 'engineering_workshop_3'], ['crew', 'cannons', 'clatter']],
     [['click', 'mtb_tab_ship'], ['click', 'mtb_crew_area_cannons'], ['hover', 'mtb_crew_card_pick_cannons:clatter']], 'crew_pick_info_cannons_clatter'],
];
const SCALES = [
    ['ui16', '?mode=game&k=1', 1.6, 3600, 1200],
    ['hd', '?mode=ingame&res=1920x1080&ui=1&show=one', 1, 2400, 1300],
];

mkdirSync(OUT, {recursive: true});
const DATA = join(tmpdir(), 'mtb_rows_shots');
rmSync(DATA, {recursive: true, force: true});
mkdirSync(DATA, {recursive: true});
const FILE = join(DATA, 'tree_design.json');
writeFileSync(FILE, readFileSync(join(ROOT, 'web/data/tree_design.json')));
const server = await startServer({root: ROOT, port: Number(process.env.MTB_PORT || 8779), tree: FILE});
const b = await launch({width: 3600, height: 1300, port: Number(process.env.MTB_CDP_PORT || 9494), profile: join(tmpdir(), 'mtb_rows_profile')}).catch(async e => { await server.stop(); throw e; });
let failed = 0;
const said = {};
const FIND = 'const find = (c, id) => { if (c.id === id) return c; for (const k of c.children) { const f = find(k, id); if (f) return f; } return null; };';
try {
    await b.send('Page.addScriptToEvaluateOnNewDocument', {source: 'window.setInterval = () => 0; window.MTB_REPORT_READ_MS = 0;'});
    const ready = () => b.until('!!(window.mtb && mtb.M && mtb.panel && mtb.root && mtb.root.pictures)', 20000);
    for (const [scale, query, K, vw, vh] of SCALES) {
        await b.send('Emulation.setDeviceMetricsOverride', {width: vw, height: vh, deviceScaleFactor: K, mobile: false});
        for (const [name, steps, actions, cut] of SHOTS) {
            await b.open(server.url + query);
            await b.eval('localStorage.clear(); 1');
            await b.reload();
            await ready();
            await b.eval(`(() => {
                const M = mtb.M, game = mtb.game, key = s => M.prefix + s;
                for (const [what, a, c] of ${JSON.stringify(steps)}) {
                    if (what === 'build') M.debug_build_to(key(a));
                    else if (what === 'gold') game.gold = a;
                    else if (what === 'crew') M.set_crew(a, c);
                    else if (what === 'order') { const r = M.order(key(a)); if (!r.ok) throw new Error('not ordered: ' + a + ': ' + (r.why || '')); }
                    else if (what === 'points') game.dev = a;
                    else if (what === 'end_turn') game.end_turn();
                }
                mtb.update(); mtb.save(); return 1;
            })()`);
            await b.eval(`localStorage.setItem('mtb_panel_tab', 'tree'); for (const k of Object.keys(localStorage)) if (k.startsWith('mtb_panel_pan_')) localStorage.removeItem(k); 1`);
            await b.reload();
            await ready();
            for (const [what, id] of actions) {
                const ok = await b.eval(`(() => { ${FIND}
                    const c = find(mtb.root, ${JSON.stringify(id)});
                    if (!c) return false;
                    if (${JSON.stringify(what)} === 'click') mtb.panel.click(c); else c.el.dispatchEvent(new MouseEvent('mouseenter'));
                    return true;
                })()`);
                if (!ok) throw new Error(`${scale} ${name}: no component ${id}`);
                await sleep(120);
            }
            await sleep(400);
            const got = await b.eval(`(() => { ${FIND}
                const rect = el => { const r = el.getBoundingClientRect(); return {x: r.left + scrollX, y: r.top + scrollY, width: r.width, height: r.height}; };
                const rows = ['rifles', 'cannons', 'bombs', 'cupolas', 'harpoon'].map(g => find(mtb.root, 'mtb_mini_crew_' + g)).filter(Boolean);
                const lines = Object.fromEntries(rows.map(r => { const st = r.children.find(k => k.id === 'state');
                    return [r.id.slice('mtb_mini_crew_'.length), {line: st ? st.GetStateText() : null, tooltip: r.tooltip || ''}]; }));
                let box;
                if (${JSON.stringify(cut)} === 'rows') {
                    const rs = rows.map(r => rect(r.el));
                    const x0 = Math.min(...rs.map(r => r.x)), y0 = Math.min(...rs.map(r => r.y));
                    box = {x: x0 - 6, y: y0 - 6, width: Math.max(...rs.map(r => r.x + r.width)) - x0 + 12, height: Math.max(...rs.map(r => r.y + r.height)) - y0 + 12};
                } else {
                    const c = find(mtb.root, ${JSON.stringify(cut)});
                    box = c ? rect(c.el) : null;
                }
                return {box, lines};
            })()`);
            if (!got.box) throw new Error(`${scale} ${name}: nothing to cut (${cut})`);
            const r = await b.send('Page.captureScreenshot', {format: 'png', captureBeyondViewport: true, clip: {...got.box, scale: 1}});
            const file = `${scale}_${name}_${cut === 'rows' ? 'rows' : 'unit'}.png`;
            writeFileSync(join(OUT, file), Buffer.from(r.data, 'base64'));
            if (cut === 'rows') said[`${scale}_${name}`] = got.lines;
            const errors = b.errors.splice(0);
            if (errors.length) { failed++; console.log(`FAIL ${scale} ${name}: ${errors.join(' | ').slice(0, 600)}`); }
            console.log(`${file}: ${Math.round(got.box.width * K)} x ${Math.round(got.box.height * K)}`);
        }
    }
    writeFileSync(join(OUT, 'rows.json'), JSON.stringify(said, null, 1));
} finally {
    await b.close();
    await server.stop();
}
process.exit(failed ? 1 : 0);
