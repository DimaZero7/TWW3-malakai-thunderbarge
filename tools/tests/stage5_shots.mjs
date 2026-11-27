// Stage 5 (docs/design/port-to-game.md, stage 5 section): a crew's unit window at the author's scale (the game's root of 1600 x 900 at 2560 x 1440
// with UI 1.6), with the buildings that give that crew bonuses standing: the lines «— в бою пока не действует» gone, the numbers the battle's.
//   node tools/tests/stage5_shots.mjs [before|after]   (a Node with a global WebSocket: C:/Users/dima/AppData/Local/nvm/v25.2.1/node.exe; MTB_PORT / MTB_CDP_PORT)
// Its own server (tools/web_serve.py, port 8778 or MTB_PORT, a copy of web/data/tree_design.json in the temp folder) and a headless Chrome.
//   rifles.png    Тир + Отсек + Хранилище, thunderers: range, reload, damage, accuracy, ammo of the riflemen
//   cannons.png   Орудийная палуба + Полигон + Сборочная линия, clatter gun: accuracy, reload, damage, range of the guns
//   bombs.png     Бомбовые люки + Торпедная галерея + грузовой люк: the bombs' ammunition, the gallery's +30 % and the hatch's +100 %
// -> build/web/shots/stage5/<before|after>/
import {readFileSync, writeFileSync, mkdirSync, rmSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {dirname, join} from 'node:path';
import {tmpdir} from 'node:os';
import {launch, startServer, sleep} from './cdp.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const OUT = join(ROOT, 'build/web/shots/stage5', process.argv[2] || 'after');
const K = 1.6;
const START = [['points', 50], ['gold', 90000]];
const SHOTS = [
    ['rifles', [...START, ['build', 'crew_weapons_2'], ['build', 'engineering_workshop_2'], ['build', 'cargo_hold_2'], ['crew', 'rifles', 'thunderers']],
     'rifles', 'mtb_crew_card_pick_rifles:thunderers'],
    ['cannons', [...START, ['build', 'mtb_guns_2'], ['build', 'crew_weapons_3'], ['build', 'engineering_workshop_3'], ['crew', 'cannons', 'clatter']],
     'cannons', 'mtb_crew_card_pick_cannons:clatter'],
    ['bombs', [...START, ['build', 'mtb_hatches_1'], ['build', 'mtb_torpedoes_1'], ['build', 'cargo_hold_3'], ['crew', 'bombs', 'stock']],
     'bombs', 'mtb_crew_card_pick_bombs:stock'],
];

mkdirSync(OUT, {recursive: true});
const DATA = join(tmpdir(), 'mtb_stage5_shots');
rmSync(DATA, {recursive: true, force: true});
mkdirSync(DATA, {recursive: true});
const FILE = join(DATA, 'tree_design.json');
writeFileSync(FILE, readFileSync(join(ROOT, 'web/data/tree_design.json')));
const server = await startServer({root: ROOT, port: Number(process.env.MTB_PORT || 8778), tree: FILE});
const b = await launch({width: 3600, height: 1200, port: Number(process.env.MTB_CDP_PORT || 9493), profile: join(tmpdir(), 'mtb_stage5_profile')}).catch(async e => { await server.stop(); throw e; });
let failed = 0;
try {
    await b.send('Page.addScriptToEvaluateOnNewDocument', {source: 'window.setInterval = () => 0; window.MTB_REPORT_READ_MS = 0;'});
    await b.send('Emulation.setDeviceMetricsOverride', {width: 3600, height: 1200, deviceScaleFactor: K, mobile: false});
    const ready = () => b.until('!!(window.mtb && mtb.M && mtb.panel && mtb.root && mtb.root.pictures)', 20000);
    for (const [name, steps, group, card] of SHOTS) {
        await b.open(server.url + '?mode=game&k=1');
        await b.eval('localStorage.clear(); 1');
        await b.reload();
        await ready();
        await b.eval(`(() => {
            const M = mtb.M, game = mtb.game, key = s => M.prefix + s;
            for (const [what, a, c] of ${JSON.stringify(steps)}) {
                if (what === 'build') M.debug_build_to(key(a));
                else if (what === 'gold') game.gold = a;
                else if (what === 'crew') M.set_crew(a, c);
                else if (what === 'points') game.dev = a;
            }
            game.end_turn();
            mtb.update(); mtb.save(); return 1;
        })()`);
        await b.reload();
        await ready();
        const lines = await b.eval(`(() => {
            const find = (c, id) => { if (c.id === id) return c; for (const k of c.children) { const f = find(k, id); if (f) return f; } return null; };
            for (const id of ['mtb_tab_ship', 'mtb_crew_area_${group}']) { const c = find(mtb.root, id); if (!c) return 'no ' + id; mtb.panel.click(c); }
            const c = find(mtb.root, ${JSON.stringify(card)});
            if (!c) return 'no ${card}';
            c.el.dispatchEvent(new MouseEvent('mouseenter'));
            return 'ok';
        })()`);
        if (lines !== 'ok') throw new Error(`${name}: ${lines}`);
        await sleep(500);
        const rect = await b.eval(`(() => { const r = mtb.root.el.getBoundingClientRect(); return {x: r.left + scrollX, y: r.top + scrollY, width: r.width, height: r.height}; })()`);
        const r = await b.send('Page.captureScreenshot', {format: 'png', captureBeyondViewport: true, clip: {...rect, scale: 1}});
        writeFileSync(join(OUT, name + '.png'), Buffer.from(r.data, 'base64'));
        const text = await b.eval(`document.body.innerText.split('\\n').filter(s => /Боезапас|Меткость|Дальность|Перезарядка|Урон|в бою/.test(s)).join(' | ')`);
        console.log(`${name}: ${Math.round(rect.width * K)} x ${Math.round(rect.height * K)}  ${text}`);
        const errors = b.errors.splice(0);
        if (errors.length) { failed++; console.log(`FAIL ${name}: ${errors.join(' | ').slice(0, 600)}`); }
    }
} finally {
    await b.close();
    await server.stop();
}
process.exit(failed ? 1 : 0);
