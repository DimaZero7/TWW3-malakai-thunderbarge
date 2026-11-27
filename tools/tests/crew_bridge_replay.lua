-- The new panel's crew bridge replayed without the game (tools/crew_bridge_offline.py loads this; docs/design/port-to-game.md 8.6): the page's
-- scenarios (build/vectors) run on the screen's model (src/tww3_mtb_ship.lua over the page's fake game, tools/tests/fake_game.lua) AND on the old
-- mod's crew module as packed (script/campaign/mod/tww3_mtb_crew.lua) with NEW_SHIP_PANEL on, in one fake campaign: the same saved values, the
-- game's events in the game's order to the old module (the completions before FactionTurnStart), the model's in the adapter's order. The old
-- module's write into memory (apply) is replaced by a recorder of what it would write: the seat plan, the choice, the ammunition, Malakai's seat.
-- After every step R.check says where the seats, the harpoon's bundle, the ammunition or the gold differ from what the model has standing, and
-- where the numbers the panel shows for a crew differ from those the battle applies beyond the known gaps (X.unapplied): the percents (the
-- tree's lines added up from the levels standing in the game's slots), the ammunition each group gets, and the numbers of the projectile row the
-- written seat carries (range, reload, damage and armour piercing, accuracy's spread) against the panel's own numbers with its bonus.
--
--   local R = <this>(Ship, CM, Fake, VR, crew_source, load_crew, X)
--     VR           tools/tests/vectors_replay.lua made over the same modules (its actions are reused as they are)
--     load_crew    function(source) running the crew module's chunk in its own environment (tools/game_lua_env.py load_mod)
--     X            the expectations of the tree (tools/crew_bridge_offline.py): bonus {group = {lines = {{key...}}, pct = {key = {kind = v}}}},
--                  rows {seat row = {range, reload, damage, ap, calib}} and base {group = {option = the same}} of the pack, malakai {seats, rows,
--                  helm_seat, helm_crew}, unapplied {"name|kind|target" = true}
--   R.world(config, sim) -> w;  R.apply(w, action) -> answer;  R.check(w, expected) -> {problem lines};  R.gaps() -> {line = count}

return function(Ship, CM, Fake, VR, CREW, load_crew, X)
    local R = {}
    local HOME = 'wh3_dlc25_dwf_malakai'
    local floor = math.floor
    local function round(x) return floor(x + 0.5) end
    local function push(list, v) list[#list + 1] = v end
    local gaps, gapOrder = {}, {}

    -- ---------------- the fake campaign the old module runs in (one per world; the globals point at the current world) ----------------
    local W = nil
    local function fire(event, ctx)
        for _, l in ipairs(W.listeners) do
            if l.event == event and (l.cond == true or l.cond(ctx)) then l.cb(ctx) end
        end
    end
    local function ours() return {name = function() return HOME end} end
    local function slotList()
        local keys = W.game.snapshot().built
        return {num_items = function() return #keys end,
                item_at = function(_, i) local k = keys[i + 1]; return {has_building = function() return true end, building = function() return k end} end}
    end
    local force = {
        command_queue_index = function() return 7 end,
        has_effect_bundle = function(_, b) return W.bundles[b] == true end,
        horde_details = function() return {is_null_interface = function() return false end, military_force_slot_list = function() return slotList() end} end,
    }
    local malakai = {has_military_force = function() return true end, military_force = function() return force end,
                     has_ancillary = function() return W.on_barge end}
    local faction = {is_human = function() return true end, treasury = function() return W.game.treasury() end,
                     military_force_list = function() return {num_items = function() return 1 end, item_at = function() return force end} end}
    _G.cm = {
        get_saved_value = function(_, k) return W.saved[k] end,
        set_saved_value = function(_, k, v) W.saved[k] = v end,
        turn_number = function() return W.game.turn() end,
        get_faction = function() return faction end,
        get_local_faction_name = function() return HOME end,
        -- every move of the treasury through cm is the OLD mechanics' (the model moves it through its game): none is expected
        treasury_mod = function(_, f, n) W.game.treasury_mod(n); push(W.moves, n) end,
        show_message_event = function(_, f, title) push(W.messages, title) end,
        apply_effect_bundle_to_force = function(_, b) W.bundles[b] = true end,
        remove_effect_bundle_from_force = function(_, b) W.bundles[b] = nil end,
    }
    _G.core = {
        svr_save_string = function(_, k, v) W.svr[k] = v end,
        add_listener = function(_, name, event, cond, cb)
            for i, l in ipairs(W.listeners) do if l.name == name then table.remove(W.listeners, i); break end end
            push(W.listeners, {name = name, event = event, cond = cond, cb = cb})
        end,
        remove_listener = function(_, name)
            for i, l in ipairs(W.listeners) do if l.name == name then table.remove(W.listeners, i); break end end
        end,
        get_tm = function()
            return {real_callback = function(_, fn, ms, name) push(W.timers, fn) end, repeat_real_callback = function() end, remove_real_callback = function() end}
        end,
    }
    _G.ModLog = function() end
    _G.tww3_mtb_campaign = {when_ready = function(cb) push(W.ready, cb) end, file_log = function(t) push(W.log, t) end,
                            find_malakai = function() return malakai end}
    _G.tww3_mtb_crew_ui = {NEW_SHIP_PANEL = true, ship_screen = function() return W.S end}

    -- the next ticks of the game: the real callbacks waiting (the bridge's turn pass)
    function R.tick(w)
        for _ = 1, 20 do
            local list = w.timers
            if #list == 0 then return end
            w.timers = {}
            for _, fn in ipairs(list) do fn() end
        end
    end

    -- the model over its game, the game's events forwarded to the old module in the game's order (8.2: every completion before Malakai's
    -- FactionTurnStart, with the slot already holding the level), then the old module started as the campaign's Lua starts
    local function boot(w, game, snap, saved)
        W = w
        w.game, w.told, w.listeners, w.ready, w.timers = game, {}, {}, {}, {}
        game.on('FactionTurnEnd', function()
            w.completing = {}
            for _, q in ipairs(game.snapshot().queue) do if q.turns_left <= 1 then push(w.completing, q.key) end end
        end)
        game.on('FactionTurnStart', function()
            for _, key in ipairs(w.completing or {}) do
                if game.standing(key) then
                    w.told[key] = true
                    fire('MilitaryForceBuildingCompleteEvent', {building = function() return key end})
                end
            end
            w.completing = nil
            fire('FactionTurnStart', {faction = ours})
        end)
        game.on('MilitaryForceBuildingCompleteEvent', function(ctx)
            if w.told[ctx.building] then w.told[ctx.building] = nil; return end
            fire('MilitaryForceBuildingCompleteEvent', {building = function() return ctx.building end})       -- a completion outside the turn (debug)
        end)
        local M = Ship.make(w.config, game, CM)
        if snap then game.restore(snap) end
        if saved then w.view = Ship.load_state(M, function(k) return w.saved[k] end) end
        w.M = M
        w.S = {M = M, game = game, save = function() for k, v in pairs(Ship.save_state(M, w.view)) do w.saved[k] = v end end,
               modules = function() return {CM = CM, Ship = Ship} end}
        M.on_change(function() w.S.save() end)          -- the screen's own listener comes first (src/tww3_mtb_ship_screen.lua S.start)
        _G.tww3_mtb_crew = nil
        load_crew(CREW)
        local C = _G.tww3_mtb_crew
        w.C = C
        -- the recording stub of the old application: what write_seats would point the seats at, and the cargo it hands to the battle
        C.apply = function()
            local rec = {choice = C.get(), plan = C.seat_plan(), cargo = C.ammo_mod(), ammo = C.ammo_pct(), malakai = C.malakai_seat(), step = w.step}
            push(w.applies, rec)
            w.last = rec
            W.svr.mtb_crew_ammo_mod = tostring(rec.cargo)
            W.svr.mtb_crew_ammo_pct = 'pct;' .. rec.ammo
            C.status = 'applied'
            return true
        end
        for _, cb in ipairs(w.ready) do cb() end
        R.tick(w)
    end

    function R.world(config, sim)
        local w = {config = config, sim = sim, saved = {}, svr = {}, moves = {}, messages = {}, bundles = {}, applies = {}, log = {}, view = {},
                   on_barge = true, step = 0}
        boot(w, Fake.new(config, sim), nil, false)
        return w
    end

    -- a save and a load: the model's strings and the old module's values in the same saved values, the game's own state kept by the game; the
    -- campaign's Lua starts again (the old module and the bridge anew)
    local function reload(w)
        W = w
        w.game.tick()
        w.S.save()
        local snap = w.game.snapshot()
        boot(w, Fake.new(w.config, w.sim), snap, true)
    end

    function R.apply(w, a)
        W = w
        w.step = w.step + 1
        local ret
        if a['do'] == 'reload' then reload(w); ret = ''
        elseif a['do'] == 'drop_locked' then ret = tostring(w.C.bridge.lose('test') and true or false)      -- the bridge, as after a load or a battle
        else ret = VR.apply(w, a) end
        -- a level stood by a script: the game tells nobody (no event), the seats follow at the next change, the turn start or the battle's start
        w.script_stood = a['do'] == 'script_stand' or a['do'] == 'script_remove'      -- (a level gone without an event: the same)
        R.tick(w)
        return ret
    end
    R.info = {}

    -- ---------------- the checks ----------------
    local function groupsOf(config)
        local out = {}
        for _, g in ipairs(config.groups) do out[g.key] = g end
        return out
    end
    -- the option the seats must carry for a group, from the model alone: its standing; its empty place of a bay is the bay where the model has the
    -- place, the plain ship (the group's start: none) where it has not
    local function expectedOption(M, g)
        local st = M.crew(g.key)
        if g.mount and st == g.mount and not M.crew_place(g.key) then return g.start end
        return st
    end
    -- the battle's percents of a group, from the tree's lines and the levels standing in the game's slots (game.standing: the level in its slot), not
    -- from the module: {ammo, accuracy, range, reload, damage}, and the code of its rows (web/js/tree_model.mjs variantCode)
    local CODE = {{'accuracy', 'a'}, {'range', 'r'}, {'reload', 't'}, {'damage', 'd'}}
    local function bonusOf(game, g)
        local out = {ammo = 0, accuracy = 0, range = 0, reload = 0, damage = 0}
        local b = X.bonus[g]
        if not b then return out, '' end
        for _, keys in ipairs(b.lines) do
            for _, k in ipairs(keys) do
                if game.standing(k) then for kind, v in pairs(b.pct[k] or {}) do out[kind] = out[kind] + v end end
            end
        end
        local parts = {}
        for _, c in ipairs(CODE) do if out[c[1]] ~= 0 then push(parts, c[2] .. string.format('%d', 100 + out[c[1]])) end end
        return out, table.concat(parts, '_')
    end
    -- what the battle's ammunition module reads: {group = percent} of the registry's string ('pct;bombs=130,rifles=130'), nil without one
    local function pctsOf(text)
        if type(text) ~= 'string' or not string.match(text, '^pct;') then return nil end
        local out = {}
        for g, v in string.gmatch(text, '([%w_]+)=(%-?%d+)') do out[g] = tonumber(v) end
        return out
    end

    -- the numbers the panel shows for every option of a place (src/tww3_mtb_crew_model.lua crew_sources, crew_bonuses, crew_ammo, apply_pct,
    -- apply_damage: the page's own) against those the battle applies: the group's ammunition percent as the registry hands it to src/tww3_mtb_ammo.lua,
    -- the percents of the weapon's kinds of the tree's lines standing, and the numbers of the projectile of the row written to the group's seats (the
    -- pack's rows, X.rows) against the panel's numbers with its bonus. A difference made only of the known gaps (X.unapplied: the tree's effects the
    -- port skips) is counted as a gap; any other is a problem.
    local KINDS = {'ammo', 'accuracy', 'range', 'reload', 'damage'}
    local function gap(line)
        if not gaps[line] then gaps[line] = 0; push(gapOrder, line) end
        gaps[line] = gaps[line] + 1
    end
    local function numbers(w, out)
        local config, game = w.config, w.game
        local sources = CM.crew_sources(config, function(k) return game.has_building(k) end, function(k) return game.standing(k) end)
        local pcts = pctsOf(w.svr.mtb_crew_ammo_pct)
        if not pcts then push(out, 'ammunition: the registry has no percents for the battle: ' .. tostring(w.svr.mtb_crew_ammo_pct)); pcts = {} end
        for _, g in ipairs(config.groups) do
            if X.owned[g.key] then
                local bonus = CM.crew_bonuses(sources, g.key)
                local applied, code = bonusOf(game, g.key)
                if (pcts[g.key] or 0) ~= applied.ammo then
                    push(out, 'ammunition ' .. g.key .. ': the battle gets ' .. tostring(pcts[g.key] or 0) .. ' %, the buildings standing give ' .. applied.ammo .. ' %')
                end
                applied.ammo = pcts[g.key] or 0
                for _, kind in ipairs(KINDS) do
                    local b = bonus[kind]
                    local unapplied, names = 0, {}
                    for _, f in ipairs(b.from) do
                        local known
                        if f.mod then known = not X.battle_mod[f.name .. '|' .. kind .. '|' .. g.key]
                        else known = X.unapplied[f.name .. '|' .. kind .. '|' .. g.key] or X.unapplied[f.name .. '|' .. kind .. '|all'] end
                        if known then unapplied = unapplied + f.value; push(names, (f.mod and '*' or '') .. f.name .. ' ' .. f.value) end
                        -- the panel's own mark (P4: «в бою пока не действует») is the known gap, no more, no less
                        if (known and true or false) ~= (f.pending and true or false) then
                            push(out, 'pending ' .. kind .. ' ' .. g.key .. ' ' .. f.name .. ': the panel ' .. tostring(f.pending) .. ', the battle lacks it ' .. tostring(known and true or false))
                        end
                    end
                    -- what the panel says the battle uses is what the battle applies
                    if b.battle ~= applied[kind] then
                        push(out, 'battle ' .. kind .. ' ' .. g.key .. ': the panel says ' .. b.battle .. ' in battle, the battle ' .. applied[kind])
                    end
                    if b.pct ~= applied[kind] then
                        if b.pct - unapplied == applied[kind] then
                            gap(kind .. ' ' .. g.key .. ': the panel ' .. b.pct .. ', the battle ' .. applied[kind] .. ' (not applied: ' .. table.concat(names, ', ') .. ')')
                        else
                            push(out, 'numbers ' .. kind .. ' ' .. g.key .. ': the panel ' .. b.pct .. ' (' .. #b.from .. ' sources), the battle ' .. applied[kind] ..
                                 ', the known gaps ' .. unapplied .. ': not explained')
                        end
                    end
                end
                -- the ammunition as a number (the group's whole): the panel's total against the battle's, both rounded as their code rounds
                for _, o in ipairs(g.options) do
                    if o.ammo ~= nil and o.seats ~= nil then
                        local shown = CM.crew_ammo({ammo = o.ammo, seats = o.seats}, bonus.ammo.pct, o.men or 0).total
                        local battle = floor(o.ammo * (100 + applied.ammo) / 100 + 0.5)
                        if battle < 1 then battle = 1 end
                        if shown ~= battle and bonus.ammo.pct == applied.ammo then
                            push(out, 'ammo ' .. g.key .. ' ' .. o.key .. ': the panel ' .. shown .. ', the battle ' .. battle .. ' with the same percent')
                        end
                    end
                end
                -- the row the seats were written with: its projectile's numbers are the panel's numbers of the standing option with the battle's percents
                local want = w.last and w.last.choice[g.key]
                local base = want and X.base[g.key] and X.base[g.key][want]
                local seat0
                for _, s in ipairs((w.C.config().groups[g.key] or {}).seats or {}) do
                    if not (w.last.malakai and s == w.last.malakai.seat) then seat0 = s; break end
                end
                local got = base and seat0 and X.rows[w.last.plan[seat0] or '']
                -- (the option's own row may keep the game's own projectile: known only for the rows of a bonus, which are ours)
                if base and not got and code ~= '' then push(out, 'rows ' .. g.key .. ' ' .. want .. ': ' .. tostring(seat0) .. ' written ' .. tostring(seat0 and w.last.plan[seat0]) .. ', no projectile known')
                elseif got then
                    local b = {}
                    for _, kind in ipairs(KINDS) do b[kind] = bonus[kind].battle end
                    local d, a = base.damage, base.ap
                    if b.damage ~= 0 then d, a = CM.apply_damage(base.damage, base.ap, b.damage) end
                    local wantRange = b.range ~= 0 and CM.apply_pct(base.range, b.range, 'range') or base.range
                    local wantReload = b.reload ~= 0 and CM.apply_pct(base.reload, b.reload, 'reload') or base.reload
                    local wantCalib = base.calib * (100 - b.accuracy) / 100
                    local said = {}
                    if got.range ~= wantRange then push(said, 'range ' .. got.range .. ', the panel ' .. wantRange) end
                    if math.abs(got.reload - wantReload) > 0.001 then push(said, 'reload ' .. got.reload .. ', the panel ' .. wantReload) end
                    if got.damage ~= d or got.ap ~= a then push(said, 'damage ' .. got.damage .. '+' .. got.ap .. ', the panel ' .. d .. '+' .. a) end
                    if math.abs(got.calib - wantCalib) > 0.0001 * math.max(1, wantCalib) then push(said, 'spread ' .. got.calib .. ', the panel\'s accuracy ' .. b.accuracy .. ' % of ' .. base.calib) end
                    if #said > 0 then push(out, 'row ' .. g.key .. ' ' .. want .. ' (' .. tostring(w.last.plan[seat0]) .. '): ' .. table.concat(said, '; ')) end
                    local line = 'the written row\'s projectile = the panel\'s numbers with the battle\'s percents: ' .. g.key .. ' ' .. (code ~= '' and code or 'own row')
                    R.info[line] = (R.info[line] or 0) + 1
                end
            end
        end
    end

    -- expected: {treasury, crew = {group = option}, order = {group = option | false}} of the page's vectors after this step
    local check
    function R.check(w, expected)
        W = w
        local out = check(w, expected)
        if #out > 0 and w.script_stood then
            -- the battle's start writes them (PendingBattle): then they must agree
            fire('PendingBattle', {})
            R.tick(w)
            out = check(w, expected)
            if #out == 0 then R.info['a level stood by a script: the seats written at the next battle start (PendingBattle)'] = (R.info['a level stood by a script: the seats written at the next battle start (PendingBattle)'] or 0) + 1 end
        end
        w.script_stood = false
        return out
    end
    check = function(w, expected)
        local out = {}
        local M, game, C = w.M, w.game, w.C
        local config = w.config
        -- the gold: the model's alone (the vectors' treasury), nothing taken or given by the old mechanics
        if expected.treasury ~= nil and game.treasury() ~= expected.treasury then
            push(out, 'treasury ' .. game.treasury() .. ', the page ' .. expected.treasury)
        end
        if #w.moves > 0 then push(out, 'the old mechanics moved the treasury: ' .. table.concat(w.moves, ', ')); w.moves = {} end
        for g, v in pairs(expected.crew or {}) do
            if M.crew(g) ~= v then push(out, 'crew ' .. g .. ' ' .. tostring(M.crew(g)) .. ', the page ' .. tostring(v)) end
        end
        for g, v in pairs(expected.order or {}) do
            local got = M.crew_order(g)
            if (got or false) ~= v then push(out, 'order ' .. g .. ' ' .. tostring(got) .. ', the page ' .. tostring(v)) end
        end
        -- what the seats were last written for, against the model now
        local last = w.last
        if not last then push(out, 'the seats were never written'); return out end
        local CONF = C.config()
        X.malakai = X.malakai or CONF.malakai
        for _, g in ipairs(config.groups) do
            if X.owned[g.key] then
                local want = expectedOption(M, g)
                if last.choice[g.key] ~= want then
                    push(out, 'seats ' .. g.key .. ': the model ' .. tostring(M.crew(g.key)) .. ' (place ' .. tostring(M.crew_place(g.key)) .. ') -> ' ..
                         tostring(want) .. ', written ' .. tostring(last.choice[g.key]))
                else
                    local _, code = bonusOf(game, g.key)
                    local spec = CONF.groups[g.key]
                    for _, seat in ipairs(spec.seats or {}) do
                        local row = (code ~= '' and CONF.seats[seat][want .. '@' .. code]) or CONF.seats[seat][want]
                        if code ~= '' and spec.armed and spec.armed[want] and not CONF.seats[seat][want .. '@' .. code] then
                            push(out, 'seat ' .. seat .. ': no row of ' .. want .. ' for the bonus ' .. code .. ' its buildings give')
                            break
                        end
                        local mk = last.malakai
                        if mk and seat == mk.seat then row = X.malakai.rows[mk.side] end
                        if last.plan[seat] ~= row then
                            push(out, 'seat ' .. seat .. ': ' .. tostring(last.plan[seat]) .. ', expected ' .. tostring(row) .. ' (' .. want .. ' bonus ' .. code .. ')')
                            break
                        end
                    end
                end
            end
        end
        -- Malakai at the rail of the model's side, a crew dwarf at the helm
        local side = M.malakai_side()
        local seat = X.malakai.seats[side]
        if last.plan[seat] ~= X.malakai.rows[side] or last.plan[X.malakai.helm_seat] ~= X.malakai.helm_crew then
            push(out, 'Malakai: side ' .. side .. ', ' .. seat .. ' ' .. tostring(last.plan[seat]) .. ', helm ' .. tostring(last.plan[X.malakai.helm_seat]))
        end
        -- and by the MODEL the written rows show (X.models: tools/seat_models.py over the pack's rows), not by their names: his own body with his
        -- rifle on his seat and nowhere else, a crew dwarf with the wheel at the helm
        if X.models then
            local rail, helm = X.models[last.plan[seat] or ''], X.models[last.plan[X.malakai.helm_seat] or '']
            if not (rail and rail.malakai and rail.rifle and not rail.wheel) then
                push(out, 'Malakai\'s model: ' .. seat .. ' shows ' .. tostring(rail and rail.variant) .. ', not his own body with his rifle')
            end
            if not (helm and helm.known and not helm.malakai and helm.wheel) then
                push(out, 'the helm\'s model: ' .. X.malakai.helm_seat .. ' shows ' .. tostring(helm and helm.variant) .. ', not a crew dwarf at the wheel')
            end
            for s, row in pairs(last.plan) do
                local m = X.models[row]
                if s ~= seat and m and m.malakai then push(out, 'a second Malakai: ' .. s .. ' shows ' .. m.variant) end
            end
        end
        X.harpoon_bundle = X.harpoon_bundle or (CONF.groups.harpoon or {}).off_bundle
        -- the ammunition the battle reads: each group's percent of the buildings standing (checked per group in numbers below); the old multiplier of
        -- what targets every group beside it
        local all = bonusOf(game, 'all')
        local cargo = 1 + all.ammo / 100
        if last.cargo ~= cargo or w.svr.mtb_crew_ammo_mod ~= tostring(cargo) then
            push(out, 'cargo: written ' .. tostring(last.cargo) .. ' / ' .. tostring(w.svr.mtb_crew_ammo_mod) .. ', standing ' .. cargo)
        end
        -- the harpoon's bundle: on the force while the harpoon's place is empty
        local h = groupsOf(config).harpoon
        if h then
            local off = expectedOption(M, h) == h.start
            if (w.bundles[X.harpoon_bundle] == true) ~= off then
                push(out, 'harpoon: model ' .. tostring(M.crew('harpoon')) .. ', the bundle that takes it away ' .. tostring(w.bundles[X.harpoon_bundle]))
            end
        end
        numbers(w, out)
        return out
    end

    function R.gaps()
        local out = {}
        for _, line in ipairs(gapOrder) do push(out, {line = line, count = gaps[line]}) end
        return out
    end
    function R.writes(w) return #w.applies end
    function R.logs(w) return w.log end
    return R
end
