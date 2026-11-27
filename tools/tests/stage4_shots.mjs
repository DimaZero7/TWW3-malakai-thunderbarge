// The page's look of the changes of 27.11.2026 (docs/design/port-to-game.md, 9) at the author's scale: the game's root of 1600 x 900 at 2560 x 1440
// with UI 1.6, one pixel of the picture a pixel of his screen.
//   node tools/tests/stage4_shots.mjs        (a Node with a global WebSocket: C:/Users/dima/AppData/Local/nvm/v25.2.1/node.exe; MTB_PORT / MTB_CDP_PORT)
// Its own server (tools/web_serve.py, port 8777 or MTB_PORT, a copy of web/data/tree_design.json in the temp folder) and a headless Chrome. Each
// state made by the page's own model (as tools/tests/ui_dump_export.mjs makes its states), the screen drawn at 1.6 device pixels a unit:
//   order_frame.png, order_frame_picker.png   the riflemen in hire: the ordered card in its own green frame (OPTIONS.order_frame, on by default)
//   short_slots.png                           slots short only of gold or points: the muted red rim, the price dimmed (OPTIONS.short_slot_marked, on)
//   no_memreader_picker.png, no_memreader_unit.png   the game without memreader Plus (?crew=fixed): the choice's foot line, a hire's panel
// -> build/web/shots/stage4/
import {readFileSync, writeFileSync, mkdirSync, rmSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {dirname, join} from 'node:path';
import {tmpdir} from 'node:os';
import {launch, startServer, sleep} from './cdp.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const OUT = join(ROOT, 'build/web/shots/stage4');
const K = 1.6;
const MID = [['points', 6], ['build', 'airship_hull_3'], ['build', 'beer_hall_1'], ['build', 'infantry_workshop_1'], ['build', 'crew_weapons_1'], ['build', 'mtb_nest_1'],
             ['build', 'engineering_workshop_1'], ['gold', 3000], ['crew', 'rifles', 'quarrellers'], ['order', 'support_radius_1'], ['end_turn'], ['order', 'cargo_hold_1'], ['gold', 1200]];
// name, the page's flags, the campaign's steps, the view's actions (click / hover a component by id), the clip: 'root' or a component's id
const SHOTS = [
    ['order_frame', '', [...MID, ['crew', 'rifles', 'pirates']], [['click', 'mtb_tab_ship'], ['click', 'mtb_crew_area_rifles']], 'root'],
    ['order_frame_picker', '', [...MID, ['crew', 'rifles', 'pirates']], [['click', 'mtb_tab_ship'], ['click', 'mtb_crew_area_rifles']], 'mtb_crew_pick_rifles'],
    ['short_slots', '', MID, [], 'root'],
    ['no_memreader_picker', '&crew=fixed', MID, [['click', 'mtb_tab_ship'], ['click', 'mtb_crew_area_rifles']], 'mtb_crew_pick_rifles'],
    ['no_memreader_unit', '&crew=fixed', MID, [['click', 'mtb_tab_ship'], ['click', 'mtb_crew_area_rifles'], ['hover', 'mtb_crew_card_pick_rifles:pirates']], 'root'],
];

mkdirSync(OUT, {recursive: true});
const DATA = join(tmpdir(), 'mtb_stage4_shots');
rmSync(DATA, {recursive: true, force: true});
mkdirSync(DATA, {recursive: true});
const FILE = join(DATA, 'tree_design.json');
writeFileSync(FILE, readFileSync(join(ROOT, 'web/data/tree_design.json')));
const server = await startServer({root: ROOT, port: 8777, tree: FILE});
const b = await launch({width: 3600, height: 1200, port: Number(process.env.MTB_CDP_PORT || 9492), profile: join(tmpdir(), 'mtb_stage4_profile')}).catch(async e => { await server.stop(); throw e; });
let failed = 0;
try {
    await b.send('Page.addScriptToEvaluateOnNewDocument', {source: 'window.setInterval = () => 0; window.MTB_REPORT_READ_MS = 0;'});
    await b.send('Emulation.setDeviceMetricsOverride', {width: 3600, height: 1200, deviceScaleFactor: K, mobile: false});
    const ready = () => b.until('!!(window.mtb && mtb.M && mtb.panel && mtb.root && mtb.root.pictures)', 20000);
    for (const [name, flags, steps, actions, clip] of SHOTS) {
        const url = server.url + '?mode=game&k=1' + flags;
        await b.open(url);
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
            const ok = await b.eval(`(() => {
                const find = (c, id) => { if (c.id === id) return c; for (const k of c.children) { const f = find(k, id); if (f) return f; } return null; };
                const c = find(mtb.root, ${JSON.stringify(id)});
                if (!c) return false;
                if (${JSON.stringify(what)} === 'click') mtb.panel.click(c); else c.el.dispatchEvent(new MouseEvent('mouseenter'));
                return true;
            })()`);
            if (!ok) throw new Error(`${name}: no component ${id}`);
            await sleep(120);
        }
        await sleep(400);
        const rect = await b.eval(`(() => {
            const find = (c, id) => { if (c.id === id) return c; for (const k of c.children) { const f = find(k, id); if (f) return f; } return null; };
            const c = ${JSON.stringify(clip)} === 'root' ? mtb.root : find(mtb.root, ${JSON.stringify(clip)});
            const r = c.el.getBoundingClientRect();
            return {x: r.left + scrollX, y: r.top + scrollY, width: r.width, height: r.height};
        })()`);
        const r = await b.send('Page.captureScreenshot', {format: 'png', captureBeyondViewport: true, clip: {...rect, scale: 1}});
        writeFileSync(join(OUT, name + '.png'), Buffer.from(r.data, 'base64'));
        const errors = b.errors.splice(0);
        if (errors.length) { failed++; console.log(`FAIL ${name}: ${errors.join(' | ').slice(0, 600)}`); }
        console.log(`${name}: ${Math.round(rect.width * K)} x ${Math.round(rect.height * K)}`);
    }
} finally {
    await b.close();
    await server.stop();
}
process.exit(failed ? 1 : 0);
