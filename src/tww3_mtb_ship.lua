-- The airship screen's buildings and crew, without the screen: the Lua of web/js/barge_buildings.js, the same module M function for function
-- (docs/design/port-to-game.md, 4.1). What may be ordered and why not, the order, cancel, demolish, the stage of each part of the drawing, the
-- news of a turn, the first step, the crew's orders; the saved state as strings (4.3).
--
--   local Ship = <this module>; local M = Ship.make(config, game, crew_model)
--     config       the generated table (tools/ship_config.mjs -> script/campaign/tww3_mtb/tww3_mtb_ship_config.lua): the levels of the author's
--                  tree, the crew groups, the parts of the drawing, the words of the places. Nothing in it is a rule: lines, inheritance, what is new
--                  on a level are already resolved by the build (tree_model.mjs)
--     game         the game's side, the interface of web/js/game_sim.js (tools/tests/fake_game.lua offline, src/tww3_mtb_game.lua in the game):
--                  treasury(), treasury_mod(delta), turn(), has_building(key), standing(key), under_construction(key) -> turns | nil,
--                  issue_building_command(key), cancel_construction(key), dismantle(key) -> bool, on(event, fn); debug_complete(key) (debug only);
--                  optional (the page's model works without them): cost(key), dev_cost(key), development_points() -> number | nil,
--                  growth() -> {now, per_turn, need, turns, max} | nil, dismantling(key), dismantle_takes(key) -> the keys a Dismantle takes,
--                  cancel_asked(key), refusal(key) -> the game's reason of a refused order | nil.
--                  issue_building_command / cancel_construction may answer 'pending': the game applies the command a moment later and tells
--                  CommandResult {key, kind} then (the model says nothing till then).
--                  Events: FactionTurnEnd, BuildingDemolished {key} (before FactionTurnStart), FactionTurnStart, MilitaryForceBuildingCompleteEvent
--                  {building} (after it), CancelAnswered {key, cancelled}, CommandResult {key, kind = 'order' | 'cancel'}
--     crew_model   src/tww3_mtb_crew_model.lua
--   Ship.save_state(M, view) -> {saved key = string}      Ship.load_state(M, get) -> view      (get(key) -> the saved string or nil)
--
-- Pure: no UI, no cm, no core, no os/io. It returns its table and sets nothing global; the running mod does not load it yet (it is packed outside
-- script/campaign/mod, which is the only folder the game runs by itself). The Russian lines are the page's, byte for byte (tools/lua_vectors.py).
-- Only the tree's way of the page is ported (data.tree_rows: a level acts while it stands in its slot); the page's older data of the mod's own
-- chains is not the game's any more.

local Ship = {}

-- ---- the game's Lua (build/port_probe/lua_env_census.txt; tools/game_lua_env.py emulates it offline) ----
-- The game replaces string.find, string.sub and string.len with UTF-8 versions: sub and len count characters, find takes 3 arguments and no
-- patterns (a 4th argument preceded broken game bindings in run 20261114-210531). The originals stay as string.find_lua / sub_lua / len_lua;
-- plain Lua 5.1 has only the originals. This module cuts and searches bytes, so it takes the originals once, here, and never calls the game's.
-- `#s` is the byte length in both (the census: #'Дух' = 6). No math.huge (nil in the game). Numbers are 32-bit floats in the game: whole
-- numbers exact up to 2^24, %d wraps above 2^31; the numbers here are written by whole() and digits() below, without %g.
local sfind = string.find_lua or string.find
local ssub = string.sub_lua or string.sub
local sbyte, sformat, sgsub, smatch, sgmatch = string.byte, string.format, string.gsub, string.match, string.gmatch

-- ---- small helpers: the page's JS idioms ----
local function push(list, v) list[#list + 1] = v end
local function includes(list, v)
    for _, x in ipairs(list) do if x == v then return true end end
    return false
end
local function find(list, fn)
    for _, x in ipairs(list) do if fn(x) then return x end end
    return nil
end
local function filter(list, fn)
    local out = {}
    for _, x in ipairs(list) do if fn(x) then push(out, x) end end
    return out
end
local function map(list, fn)
    local out = {}
    for i, x in ipairs(list) do out[i] = fn(x) end
    return out
end
local function join(list, sep) return table.concat(list, sep) end
local function copy(list)
    local out = {}
    for i, x in ipairs(list) do out[i] = x end
    return out
end
-- a stable sort (Array.prototype.sort is stable; table.sort is not): insertion, the lists are short
local function ssort(list, less)
    for i = 2, #list do
        local v, j = list[i], i - 1
        while j >= 1 and less(v, list[j]) do list[j + 1] = list[j]; j = j - 1 end
        list[j + 1] = v
    end
    return list
end
local function starts(s, p) return ssub(s, 1, #p) == p end
local function truthy(s) return s ~= nil and s ~= false and s ~= '' and s ~= 0 end
local floor = math.floor
-- a whole number in digits: %d below 2^31 (above it wraps: the census, %d of 3e9 = -2147483648), %.0f beyond (exact for any whole number)
local TWO31 = 2147483648
local function whole(n)
    if n > -TWO31 and n < TWO31 then return sformat('%d', n) end
    return sformat('%.0f', n)
end
Ship.whole = whole
-- a fraction to n significant digits, the trailing zeros cut (%.Nf; no %g in vanilla scripts). 9 digits hold any float32 exactly: the saved
-- state reads back the game's number bit for bit. 6 digits are what the player reads: the same text from a float32 and from a double when the
-- number has at most 6 digits (16.6, where tostring writes 16.60000038147 in the game)
-- (the place of the first digit is read off the printed number, never computed: a * 10 rounds differently in a float and in a double)
local function digits(v, n)
    local a = v < 0 and -v or v
    local p
    if a >= 1 then
        p = n - #whole(floor(a))
        if p < 0 then p = 0 end
    else
        local zeros = smatch(sformat('%.50f', a), '^0%.(0*)[1-9]')
        if not zeros then return '0' end
        p = n + #zeros
    end
    local s = sformat('%.' .. whole(p) .. 'f', v)
    if sfind(s, '.', 1, true) then s = sgsub(sgsub(s, '0+$', ''), '%.$', '') end
    if s == '-0' then s = '0' end
    return s
end
Ship.digits = digits
-- a number as a JS template writes it (`${n}`): a whole number in full, a fraction to 6 significant digits
local function num(n)
    if type(n) ~= 'number' then return tostring(n) end
    if n ~= n or n == 1 / 0 or n == -1 / 0 then return tostring(n) end
    if n == floor(n) then return whole(n) end
    return digits(n, 6)
end
Ship.num = num
-- the first letter up, as JS toUpperCase: ASCII and the Cyrillic of the texts (а-я, ё). A table of the letters: no string.char
local UPPER = {}
do
    local lo, up = 'abcdefghijklmnopqrstuvwxyz', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    for i = 1, #lo do UPPER[ssub(lo, i, i)] = ssub(up, i, i) end
    lo, up = 'абвгдеёжзийклмнопрстуфхцчшщъыьэюя', 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
    for i = 1, #lo, 2 do UPPER[ssub(lo, i, i + 1)] = ssub(up, i, i + 1) end      -- two bytes a letter
end
local function upper_first(s)
    local u = UPPER[ssub(s, 1, 1)]
    if u then return u .. ssub(s, 2) end
    u = UPPER[ssub(s, 1, 2)]
    if u then return u .. ssub(s, 3) end
    return s
end
Ship.upper_first = upper_first

function Ship.turns_text(n)
    local m10, m100 = n - floor(n / 10) * 10, n - floor(n / 100) * 100
    local word = 'ходов'
    if m10 == 1 and m100 ~= 11 then word = 'ход'
    elseif m10 >= 2 and m10 <= 4 and (m100 < 12 or m100 > 14) then word = 'хода' end
    return num(n) .. ' ' .. word
end
local turnsText = Ship.turns_text

function Ship.make(config, game, crewModel)
    local M = {game = game, prefix = config.prefix, config = config}
    -- the page's own requirements over the mod's data and the nodes shown but not orderable yet: empty in the game (kept for the line-for-line port)
    M.extra_requires = {}
    M.not_connected = {}
    local prefix = config.prefix
    local TREE = config.tree ~= false
    local levels, levelList = {}, {}
    for _, row in ipairs(config.levels) do
        if not levels[row.key] then push(levelList, row) end
        levels[row.key] = row
    end
    local function needsOf(row)
        local out = copy(row.requires)
        for _, k in ipairs(M.extra_requires[row.key] or {}) do push(out, k) end
        return out
    end
    local chains = {}
    for _, c in ipairs(config.chains) do
        local ls = {}
        for _, k in ipairs(c.levels) do push(ls, levels[k]) end
        chains[c.key] = {key = c.key, levels = ls}
    end
    -- the hull's levels and their tier (hull_tiers: key -> tier, in the page's order)
    local hullTier, hullOrder, hullByTier = {}, {}, {}
    for _, h in ipairs(config.hull_tiers) do
        if hullTier[h.key] == nil then push(hullOrder, h.key) end
        hullTier[h.key] = h.tier
    end
    for _, k in ipairs(hullOrder) do
        local t = hullTier[k]
        if not hullByTier[t] then hullByTier[t] = levels[k] end
    end
    local groups, groupOrder = {}, {}
    for _, g in ipairs(config.groups) do
        local options, optionOrder = {}, {}
        for _, o in ipairs(g.options) do options[o.key] = o; push(optionOrder, o.key) end
        groups[g.key] = {key = g.key, name = g.name, start = g.start, mount = g.mount, options = options, option_order = optionOrder}
        push(groupOrder, g.key)
    end
    M.groups, M.group_order = groups, groupOrder
    local parts, partOrder = {}, {}
    for _, p in ipairs(config.parts or {}) do parts[p.key] = p; push(partOrder, p.key) end
    M.part_order = partOrder

    -- the game's own words for a building whose requirement is not met (local_ru: campaign_localised_strings_string_building_required)
    M.REQUIRES = 'Требуется постройка: '
    M.REQUIRES_MANY = 'Требуются постройки: '
    local message = nil
    local changed = {}
    function M.on_change(fn) push(changed, fn) end
    local function fire() for _, fn in ipairs(changed) do fn() end end

    function M.level(key) return levels[key] or levels[prefix .. key] end
    local hullChain = {key = 'hull', levels = {}}
    function M.chain(key)
        if key == 'hull' then return hullChain end
        return chains[key]
    end
    function M.hull_tier()
        local tier = 0
        for _, k in ipairs(hullOrder) do
            if game.has_building(k) then tier = math.max(tier, hullTier[k]) end
        end
        return tier
    end

    -- the hull a tier asks for: the hull level of that tier, else the lowest hull above it; nil when the tree has none
    local function hullFor(tier)
        if hullByTier[tier] then return hullByTier[tier] end
        local list = {}
        for _, k in ipairs(hullOrder) do if hullTier[k] >= tier then push(list, k) end end
        ssort(list, function(a, b) return hullTier[a] < hullTier[b] end)
        return list[1] and levels[list[1]] or nil
    end
    local function belowOf(row)
        local chain = M.chain(row.chain)
        return chain and find(chain.levels, function(l) return l.level == row.level - 1 end) or nil
    end
    -- The direct requirements of a level that do not stand yet, nearest first (barge_buildings.js M.missing)
    function M.missing(key)
        local row = M.level(key)
        if not row then return {} end
        local out = {}
        local function add(k)
            if k and k ~= row.key and not includes(out, k) and not game.has_building(k) then push(out, k) end
        end
        local below = belowOf(row)
        if below then add(below.key) end
        for _, k in ipairs(needsOf(row)) do add(k) end
        if hullTier[row.key] == nil and row.tier > M.hull_tier() then
            local h = hullFor(row.tier)
            if h then add(h.key) else push(out, 'tier:' .. num(row.tier)) end
        end
        local function left(k)
            if starts(k, 'tier:') then return 1e6 end
            return #filter(M.needs_all(k), function(x) return not game.has_building(x) end)
        end
        local items = {}
        for i, k in ipairs(out) do push(items, {k = k, i = i, d = left(k)}) end
        ssort(items, function(a, b) return a.d < b.d or (a.d == b.d and a.i < b.i) end)
        return map(items, function(x) return x.k end)
    end
    function M.requires_text(keys)
        local names = map(keys, function(k)
            if starts(k, 'tier:') then return 'корпус яруса ' .. ssub(k, 6) end
            local l = M.level(k)
            return '«' .. (l and l.name or ssub(k, #prefix + 1)) .. '»'
        end)
        return (#keys > 1 and M.REQUIRES_MANY or M.REQUIRES) .. join(names, ', ')
    end

    -- the price of a level as the game takes it: its gold (GAME: CreateCost(this)) and its development points (DevelopmentPointCost(this)); the
    -- force's points now (HordeContext.DevelopmentPoints), nil when the game does not say (then the game alone judges them)
    function M.cost(key)
        local row = M.level(key)
        if game.cost then return game.cost(row.key) end
        return row.cost
    end
    function M.dev(key)
        local row = M.level(key)
        if game.dev_cost then return game.dev_cost(row.key) end
        return row.dev or 0
    end
    function M.points()
        if game.development_points then return game.development_points() end
        return nil
    end
    -- the game's words for the points of a horde's building (local_ru: «Недостаточно избытка населения», «Требуемый избыток населения»)
    M.POINTS = 'избытка населения'
    M.POINTS_NOM = 'избыток населения'
    -- the horde's growth as the game counts it (AccumulatedGrowth, GrowthPerTurn, GrowthThresholdForPoint, TurnsUntilNextGrowthPoint,
    -- HasMaxDevelopmentPoints): {now, per_turn, need, turns, max}; nil when the game does not say
    function M.growth()
        if game.growth then return game.growth() end
        return nil
    end
    -- a building being dismantled: the game takes it at the end of the turn, it stands till then
    local function going(row) return (game.dismantling and game.dismantling(row.key)) and true or false end
    -- what a dismantle of a level takes (the game: the slot's whole building, its lower levels with it; run 20261115-012811), the top first
    local function takesOf(row)
        local keys = game.dismantle_takes and game.dismantle_takes(row.key) or {row.key}
        local out = {}
        for _, k in ipairs(keys) do local l = M.level(k); if l then push(out, l) end end
        return out
    end
    -- the standing level of a line being dismantled (its mark), and the names of what goes with it
    local function goingTop(row)
        local chain = M.chain(row.chain)
        if chain then
            for i = #chain.levels, 1, -1 do
                if game.standing(chain.levels[i].key) then return chain.levels[i] end
            end
        end
        return row
    end
    local function namesOf(rows) return join(map(rows, function(r) return '«' .. r.name .. '»' end), ', ') end
    local function goesText(rows) return namesOf(rows) .. ' ' .. (#rows > 1 and 'уйдут' or 'уйдёт') .. ' в конце хода' end
    local function goingNeeds(row)
        local list = {}
        local below = belowOf(row)
        if below then push(list, below) end
        for _, k in ipairs(needsOf(row)) do local l = M.level(k); if l then push(list, l) end end
        return filter(list, function(r) return game.has_building(r.key) and going(r) end)
    end

    -- a command the game applies a moment later (the slot read right after it still shows the old state, run 20261115-012811; the adapter reads
    -- it again on the game's next ticks and tells CommandResult {key, kind}): till then nothing is said, the slot shows it waiting.
    -- key -> {kind = 'order' | 'cancel', cost, dev}
    local pending = {}
    function M.pending(key)
        local row = M.level(key)
        if row and pending[row.key] then return pending[row.key].kind end
        return nil
    end
    -- the building window's instruction line while a command waits for the game (instead of «Щелчок — …»); '' when nothing waits
    function M.pending_note(key)
        local st = M.status(key)
        if st.pending == 'order' then return 'Заказ отправлен, ждём ответа игры.' end
        if st.pending == 'cancel' then return 'Строится, осталось ' .. turnsText(st.turns) .. '. Отмена отправлена, ждём ответа игры.' end
        return ''
    end

    -- {state = built | dismantling | building | open | locked | unknown, turns, asked, pending, why, missing, poor, short}
    function M.status(key)
        local row = M.level(key)
        if not row then return {state = 'unknown', why = 'Нет в выгрузке: ' .. key} end
        if game.has_building(row.key) then
            if going(row) then return {state = 'dismantling', why = 'Сносится: ' .. goesText(takesOf(goingTop(row)))} end
            return {state = 'built'}
        end
        local turns = game.under_construction(row.key)
        local p = pending[row.key]
        if turns ~= nil then
            local st = {state = 'building', turns = turns}
            if game.cancel_asked and game.cancel_asked(row.key) then st.asked = true end
            if p then st.pending = p.kind end
            return st
        end
        if p and p.kind == 'order' then return {state = 'building', turns = row.turns, pending = 'order'} end
        local missing = M.missing(row.key)
        if #missing > 0 then return {state = 'locked', why = M.requires_text(missing), missing = missing} end
        local gone = goingNeeds(row)
        if #gone > 0 then return {state = 'locked', why = '«' .. gone[1].name .. '» сносится: уйдёт в конце хода'} end
        local chain = M.chain(row.chain)
        local busy = chain and find(chain.levels, function(l) return game.under_construction(l.key) ~= nil end)
        if busy then return {state = 'locked', why = 'Уже строится «' .. busy.name .. '»'} end
        if M.not_connected[row.key] then return {state = 'locked', why = 'Пока не подключено на странице'} end
        local dev, have = M.dev(row.key), M.points()
        if dev > 0 and have ~= nil and have < dev then return {state = 'locked', why = 'Не хватает ' .. M.POINTS .. ': нужно ' .. num(dev), short = true} end
        if game.treasury() < M.cost(row.key) then return {state = 'locked', why = 'Не хватает золота: нужно ' .. num(M.cost(row.key)), poor = true} end
        return {state = 'open'}
    end

    local ordered       -- below: the order's outcome read from the game, said
    function M.order(key)
        local row = M.level(key)
        local before = M.status(key)
        if before.state ~= 'open' then return {ok = false, why = before.why or 'Нельзя заказать'} end
        local cost, dev = M.cost(row.key), M.dev(row.key)
        -- GAME: the order is the game's command (src/tww3_mtb_game.lua); the game takes the gold and the points. 'pending': it is applied a moment
        -- later (CommandResult below)
        if game.issue_building_command(row.key) == 'pending' then
            pending[row.key] = {kind = 'order', cost = cost, dev = dev}
            -- the foot line from the click on: the wait, never the last verdict (run 20261115-030121)
            message = 'Заказ «' .. row.name .. '» отправлен, ждём ответа игры.'
            fire()
            return {ok = true, kind = 'pending'}
        end
        local out = ordered(row, cost, dev)
        fire()
        return out
    end
    -- check after the order: the game may refuse it while answering ok. Read the slot again; the game's reason when it gives one
    function ordered(row, cost, dev)
        if game.under_construction(row.key) == nil then
            local why = game.refusal and game.refusal(row.key) or nil
            message = 'Заказ «' .. row.name .. '» не прошёл: ' .. (truthy(why) and why or 'игра его не приняла') .. '.'
            return {ok = false, why = message}
        end
        local points = ''
        if dev > 0 then points = ' и ' .. num(dev) .. ' ед. ' .. M.POINTS end
        message = 'Заказано: «' .. row.name .. '», ' .. num(cost) .. ' золота' .. points .. ', готово через ' .. turnsText(row.turns) .. '.'
        return {ok = true}
    end

    -- why a level cannot be ordered now, as a sentence; '' when it can be ordered (or stands, or is being built)
    function M.reason(key)
        local st = M.status(key)
        if st.state == 'dismantling' then return st.why .. '.' end
        if st.state ~= 'locked' and st.state ~= 'unknown' then return '' end
        if st.short then return 'Не хватает ' .. M.POINTS .. ': нужно ' .. num(M.dev(key)) .. ', есть ' .. num(M.points()) .. '.' end
        if st.poor then return 'Не хватает золота: нужно ' .. num(M.cost(key)) .. ', в казне ' .. num(game.treasury()) .. '.' end
        return (st.why or 'Недоступно') .. '.'
    end
    function M.refuse(key)
        local why = M.reason(key)
        if why == '' then return false end
        message = why
        fire()
        return true
    end

    -- the same command once more; a construction of an earlier turn: the game asks first in its own window, the panel waits (CancelAnswered)
    local function cancelled(row)
        local back = 'золото вернулось'
        if M.dev(row.key) > 0 then back = 'золото и ' .. M.POINTS_NOM .. ' вернулись' end
        return 'Отменено: «' .. row.name .. '», ' .. back .. '.'
    end
    local function asked(row) return (game.cancel_asked and game.cancel_asked(row.key)) and true or false end
    local function uncancelled(row)
        if game.under_construction(row.key) ~= nil then
            if asked(row) then message = 'Отмена «' .. row.name .. '»: ответьте в окне игры.'
            else message = 'Отмена «' .. row.name .. '» не прошла: игра её не приняла.' end
            return {ok = false, why = message}
        end
        message = cancelled(row)
        return {ok = true}
    end
    function M.cancel(key)
        local row = M.level(key)
        if game.under_construction(row.key) == nil or pending[row.key] then return {ok = false} end
        if asked(row) then return {ok = false, why = 'Отмена «' .. row.name .. '»: ответьте в окне игры.'} end
        if game.cancel_construction(row.key) == 'pending' then
            pending[row.key] = {kind = 'cancel'}
            message = 'Отмена «' .. row.name .. '» отправлена, ждём ответа игры.'
            fire()
            return {ok = true, kind = 'pending'}
        end
        local out = uncancelled(row)
        fire()
        return out
    end
    -- the game applied a waiting command (or the adapter gave up waiting): what it did is read now, and said
    game.on('CommandResult', function(ctx)
        local row = M.level(ctx.key)
        local p = row and pending[row.key]
        if not p then return end
        pending[row.key] = nil
        if p.kind == 'order' then ordered(row, p.cost, p.dev) else uncancelled(row) end
        fire()
    end)
    game.on('CancelAnswered', function(ctx)
        local row = M.level(ctx.key)
        if not row then return end
        if ctx.cancelled then message = cancelled(row)
        else message = 'Стройка «' .. row.name .. '» продолжается: отмену не подтвердили.' end
        fire()
    end)

    function M.can_demolish(key)
        local row = M.level(key)
        if not row or not game.has_building(row.key) then return {ok = false, why = 'Не построено'} end
        -- the hull carries everything: the game has no dismantle for it (CanDismantle = false)
        if hullTier[row.key] ~= nil then return {ok = false, why = 'Корпус не сносится: на нём держится весь корабль'} end
        if going(row) then return {ok = false, why = 'Уже сносится: постройка уйдёт в конце хода'} end
        if not game.standing(row.key) then
            local chain = M.chain(row.chain)
            local top = nil
            if chain then
                for i = #chain.levels, 1, -1 do
                    if game.standing(chain.levels[i].key) then top = chain.levels[i]; break end
                end
            end
            return {ok = false, why = 'Сначала снесите «' .. (top and top.name or 'верхний уровень') .. '»: он стоит на этой постройке'}
        end
        -- what stands on any level the dismantle takes (the game takes the lower levels of the line with it)
        local takes = map(takesOf(row), function(r) return r.key end)
        local needing = filter(levelList, function(l)
            if includes(takes, l.key) or not game.has_building(l.key) then return false end
            return find(needsOf(l), function(k) return includes(takes, k) end) ~= nil
        end)
        if #needing > 0 then return {ok = false, why = 'Сначала снесите «' .. needing[1].name .. '»: ей нужна эта постройка'} end
        local chain = M.chain(row.chain)
        local busy = chain and find(chain.levels, function(l) return game.under_construction(l.key) ~= nil end)
        if busy then return {ok = false, why = 'Сначала отмените стройку «' .. busy.name .. '»'} end
        return {ok = true}
    end

    local demolishSaid      -- below, with the crew: what a demolish takes, as a sentence
    function M.demolish(key)
        local row = M.level(key)
        if not M.can_demolish(key).ok then return {ok = false, why = M.can_demolish(key).why} end
        -- GAME: Dismantle after its CanDismantle; the building stands until the turn ends, then BuildingDemolished; the game pays back part of its
        -- price then (M.refund)
        local said = demolishSaid(row)
        if not game.dismantle(row.key) then
            message = 'Снос «' .. row.name .. '» не прошёл: игра его не приняла.'
            fire()
            return {ok = false, why = message}
        end
        message = 'Снос заказан: ' .. said
        fire()
        return {ok = true}
    end
    -- what a demolish will take, said before it is confirmed (the round button's tooltip) and when it is ordered: every level that goes, the crew
    -- places it closes, the crew and the orders that go with them. '' when it cannot be demolished
    function M.demolish_preview(key)
        if not M.can_demolish(key).ok then return '' end
        return 'Снос: ' .. demolishSaid(M.level(key))
    end

    -- ---- the stage of a part of the drawing: pencil, build, ink; none for a part not connected ----
    M.all_parts = false
    local partOpeners = {}
    for _, row in ipairs(levelList) do
        for _, p in ipairs(row.parts or {}) do
            partOpeners[p] = partOpeners[p] or {}
            push(partOpeners[p], row.key)
        end
    end
    function M.part_openers(part) return partOpeners[part] or {} end
    M.carrier = nil
    for _, k in ipairs(partOrder) do if parts[k].carrier then M.carrier = k; break end end
    function M.carried() return not M.carrier or M.stage(M.carrier) == 'ink' end
    function M.stage(part)
        local p = parts[part]
        if not p then return 'none' end
        if M.all_parts then return 'ink' end
        if M.carrier and part ~= M.carrier and not p.base and not M.carried() then return 'none' end
        local keys = {}
        if p.building then push(keys, prefix .. p.building) end
        for _, k in ipairs(partOpeners[part] or {}) do push(keys, k) end
        if not p.enabled or #keys == 0 then return 'none' end
        local states = map(keys, function(k)
            if includes(partOpeners[part] or {}, k) and M.status(k).state == 'built' and not M.stands(k) then return 'pencil' end
            return M.status(k).state
        end)
        if includes(states, 'built') then return 'ink' end
        if includes(states, 'building') then return 'build' end
        return 'pencil'
    end

    local turnLine = nil
    -- the turn's report: what the game's events of the turn's start told stays the player's news until the panel has been on the screen with it,
    -- also when the panel was closed when it happened (the screen marks it read a moment after the panel shows it). Till then a click's line
    -- comes after it in the foot row, not instead of it, and the HUD's button carries the game's mark. {turn, text, read}
    local report = nil
    function M.report()
        if report and not report.read and report.turn == game.turn() then return report.text end
        return nil
    end
    function M.report_read() if report then report.read = true end end
    -- what an event of the game has just said (message) is the report; more: added to a report not read yet (a crew gone after the turn's start)
    local function told(more)
        if not truthy(message) then return end
        local r = M.report()
        if more and r then message = r .. ' ' .. message end
        report = {turn = game.turn(), text = message, read = false}
    end
    -- the foot row: the unread report first, then what the player did since
    function M.message()
        local r = M.report()
        if r and truthy(message) and message ~= r then return r .. ' ' .. message end
        return r or message
    end
    function M.message_snapshot()
        return {text = message, turn_line = turnLine and {turn = turnLine.turn, text = turnLine.text} or nil,
                report = report and {turn = report.turn, text = report.text, read = report.read} or nil}
    end
    function M.set_message_silently(s)
        message = (s and type(s.text) == 'string' and s.text ~= '') and s.text or nil
        turnLine = (s and s.turn_line and type(s.turn_line.text) == 'string') and {turn = tonumber(s.turn_line.turn), text = s.turn_line.text} or nil
        report = (s and s.report and type(s.report.text) == 'string') and {turn = tonumber(s.report.turn), text = s.report.text, read = truthy(s.report.read) and true or false} or nil
    end

    -- every level a building needs, all the way down, the deepest first. It reads only the tree (no game state): kept per key while no extra
    -- requirement is set (in the game none ever is), a copy handed out (the panel asks ~2000 times a refresh: the session's profile)
    local needsMemo = {}
    local walkNeeds
    function M.needs_all(key)
        if next(M.extra_requires) ~= nil then return walkNeeds(key) end
        local m = needsMemo[key]
        if not m then m = walkNeeds(key); needsMemo[key] = m end
        return copy(m)
    end
    function walkNeeds(key)
        local out, seen = {}, {}
        local function walk(k)
            local row = M.level(k)
            if not row or seen[row.key] then return end
            seen[row.key] = true
            local below = belowOf(row)
            if below then walk(below.key) end
            for _, r in ipairs(needsOf(row)) do walk(r) end
            push(out, row.key)
        end
        walk(key)
        return out
    end
    -- debug of the page only (the fake game's debug_complete): never in the game
    function M.debug_build_to(key)
        for _, k in ipairs(M.needs_all(key)) do if not M.not_connected[k] then game.debug_complete(k) end end
        message = nil
        fire()
    end

    local side = 'left'
    local sideChosen = false
    function M.set_side_silently(s) side = s end
    function M.malakai_side() return side end
    function M.side_hint() return not sideChosen end
    function M.set_side_chosen_silently(v) sideChosen = truthy(v) end
    function M.set_malakai_side(s)
        if s == side then return end
        side = s
        sideChosen = true
        message = 'Малакай встанет на ' .. (s == 'left' and 'левый' or 'правый') .. ' борт.'
        fire()
    end

    -- ---- the crew: what stands in a group of seats and what is ordered for the next turn (crew_model.lua) ----
    local crew, crewKeys = {}, {}       -- group -> {standing, order}; the groups in the order they first got a state (the page's object keys)
    local function setCrew(g, st)
        if crew[g] == nil then push(crewKeys, g) end
        crew[g] = st
    end
    local function setGold(gold)        -- the page writes game.gold; the game moves the treasury by the difference
        local d = gold - game.treasury()
        if d ~= 0 then game.treasury_mod(d) end
    end
    -- group -> option -> the building levels that open it
    local openers = {}
    for _, row in ipairs(levelList) do
        for _, u in ipairs(row.unlocks or {}) do
            openers[u.group] = openers[u.group] or {}
            openers[u.group][u.option] = openers[u.group][u.option] or {}
            push(openers[u.group][u.option], row)
        end
    end
    local function cheap(r)
        if TREE then return #M.needs_all(r.key) * 100000 + r.cost end
        return r.tier * 100000 + r.cost
    end
    local function stands(r)
        if TREE then return game.standing(r.key) end
        return game.has_building(r.key)
    end
    function M.stands(key) local r = M.level(key); return (r and stands(r)) and true or false end
    local function opener(g, o)
        local list = (openers[g] or {})[o]
        if not list then return nil end
        local s = find(list, stands)
        if s then return s end
        return ssort(copy(list), function(a, b) return cheap(a) < cheap(b) end)[1]
    end
    M.opener = opener
    local function emptyOf(g) return groups[g].mount or groups[g].start end
    local function opens(g, o)
        local list = (openers[g] or {})[o] or {}
        return find(list, stands) ~= nil
    end
    function M.crew_place(g)
        local group = groups[g]
        if not group or not M.carried() then return false end
        if group.mount then return opens(g, group.mount) end
        for _, o in ipairs(group.option_order) do
            if o ~= group.start and opens(g, o) then return true end
        end
        return false
    end
    function M.place_opener(g)
        local group = groups[g]
        if not group then return nil end
        if group.mount then return opener(g, group.mount) end
        local list = {}
        for _, o in ipairs(group.option_order) do
            if o ~= group.start then local r = opener(g, o); if r then push(list, r) end end
        end
        local s = find(list, stands)
        if s then return s end
        return ssort(list, function(a, b) return cheap(a) < cheap(b) end)[1]
    end
    local function stateOf(g) return crew[g] or {standing = emptyOf(g), order = nil} end
    -- what of the ship works now (barge_buildings.js; docs/design/port-to-game.md, stage 4): the adapter's force_lost() ('wounded' | 'none' | nil:
    -- Malakai has no force) and crew_fixed() ('memreader' | nil: the crew's seats cannot be written)
    M.NO_FORCE = {wounded = 'Малакай ранен и его войска нет: постройки и экипаж барки снова будут доступны, когда он вернётся.',
                  none = 'У Малакая нет войска: постройки и экипаж барки будут доступны, когда оно появится.'}
    M.CREW_FIXED = {memreader = 'Экипаж не меняется: нужен мод memreader Plus (он не подключён или не подходит к этой версии игры). В бою на барке стоковый экипаж.'}
    M.CREW_WAITS = 'Заказ экипажа ждёт: без мода memreader Plus экипаж не меняется.'
    M.CREW_FIXED_FOOT = 'Экипаж не меняется: нужен мод memreader Plus.'
    function M.force_lost()
        if not game.force_lost then return nil end
        local v = game.force_lost()
        if truthy(v) then return v end
        return nil
    end
    function M.crew_fixed()
        local k = game.crew_fixed and game.crew_fixed() or nil
        if not truthy(k) then return nil end
        return M.CREW_FIXED[k] or M.CREW_FIXED.memreader
    end
    -- the crew serves and is paid for: its seats can be written, Malakai has his force, the adapter says he is on the barge (crew_pays)
    local function crewPays()
        return not M.crew_fixed() and not M.force_lost() and (game.crew_pays == nil or game.crew_pays()) and true or false
    end
    local function ctxOf(g)
        return {start = emptyOf(g), gold = game.treasury(),
                hire = function(o) return (groups[g].options[o] or {}).hire or 0 end,
                unlocked = function(o) return o == emptyOf(g) or (M.crew_place(g) and opens(g, o)) end}
    end
    function M.crew(group) return stateOf(group).standing end
    function M.crew_order(group) local o = stateOf(group).order; return o and o.option or nil end
    function M.crew_options(group)
        local g, ctx = groups[group], ctxOf(group)
        local function rank(k) local b = opener(group, k); return b and cheap(b) or 0 end
        local empty = emptyOf(group)
        local list = {}
        for _, k in ipairs(g.option_order) do
            local o = g.options[k]
            if not o.hidden and (k == empty or opener(group, k)) then
                push(list, {key = k, i = #list, name = o.name, hire = o.hire, upkeep = o.upkeep, empty = k == empty, building = opener(group, k), unlocked = ctx.unlocked(k)})
            end
        end
        local ranks = {}
        for _, x in ipairs(list) do ranks[x.key] = rank(x.key) end
        return ssort(list, function(a, b)
            if a.empty then return not b.empty end
            if b.empty then return false end
            local ra, rb = ranks[a.key], ranks[b.key]
            return ra < rb or (ra == rb and a.i < b.i)
        end)
    end
    local function upkeepOf(g, o) return (groups[g].options[o] or {}).upkeep or 0 end
    function M.crew_upkeep()
        local sum = 0
        for _, g in ipairs(groupOrder) do sum = sum + upkeepOf(g, M.crew(g)) end
        return sum
    end
    function M.crew_upkeep_next()
        local sum = 0
        for _, g in ipairs(groupOrder) do sum = sum + upkeepOf(g, M.crew_order(g) or M.crew(g)) end
        return sum
    end
    -- the words of a group's place (blueprint.json crew_areas, words): the riflemen's by default
    local RIFLES = {at = 'у бортов', stand = 'Стоят у бортов', come = 'встанут к бортам', came = 'встали к бортам', leave = 'сойдут с бортов', left = 'стрелки сошли с бортов',
                    nobody = 'У бортов никого', empty_name = 'пустые борта', who = 'Стрелки'}
    M.words = {}
    for _, g in ipairs(config.groups) do if g.words then M.words[g.key] = g.words end end
    -- option: the kind the words speak of; a kind named in the singular (its gram: m, f, n) takes the place's words.one (barge_buildings.js)
    function M.crew_words(g, option)
        local out = {}
        for k, v in pairs(RIFLES) do out[k] = v end
        for k, v in pairs(M.words[g] or {}) do out[k] = v end
        local one = out.one or {}
        out.one = nil
        local o = option and groups[g] and groups[g].options[option]
        local gram = o and o.gram
        if gram then
            if one.come then out.come = one.come end
            if one.stand then out.stand = one.stand end
            if one['came_' .. gram] then out.came = one['came_' .. gram] end
        end
        return out
    end
    local function nameOf(g, o)
        if o == emptyOf(g) then return M.crew_words(g).empty_name end
        return '«' .. groups[g].options[o].name .. '»'
    end
    local function sayResult(g, r, done)
        local n, start, w = nameOf(g, r.option), emptyOf(g), M.crew_words(g, r.option)
        if r.kind == 'locked' then return {bad = true, text = 'Заперто: ' .. n .. ' откроет постройка «' .. opener(g, r.option).name .. '»'} end
        if r.kind == 'poor' then return {bad = true, text = 'Не хватает золота на ' .. n .. ': найм ' .. num(r.hire) .. ', есть ' .. num(r.have)} end
        if r.kind == 'kept' then
            if r.why == 'ordered' then
                return {text = r.option == start and 'Экипаж уже сходит в начале хода' or (n .. ' уже в найме')}
            end
            return {text = r.option == start and w.nobody or (n .. ' уже ' .. w.at)}
        end
        local back, willBack = '', ''
        if truthy(r.back) then back = ', вернулось ' .. num(r.back); willBack = ', вернётся ' .. num(r.back) end
        if r.kind == 'cancelled' then
            if done then return {text = 'Заказ на ' .. nameOf(g, r.option) .. ' снят' .. back} end
            return {text = 'Снять заказ на ' .. nameOf(g, r.option) .. willBack .. ': ' .. w.at .. ' остаются, кто стоит'}
        end
        if r.option == start then
            if done then return {text = 'Экипаж сойдёт в начале хода' .. back} end
            return {text = 'Снять экипаж в начале хода' .. willBack}
        end
        local instead = ''
        if r.instead and r.instead ~= start then instead = ' вместо ' .. nameOf(g, r.instead) end
        if done then return {text = 'В найме ' .. n .. instead .. ': списано ' .. num(r.taken) .. back .. ', ' .. w.come .. ' в начале хода'} end
        return {text = 'Нанять ' .. n .. instead .. ': найм ' .. num(r.taken) .. willBack .. ', ' .. w.come .. ' в начале хода'}
    end
    local notes = {}
    function M.crew_note(group) return notes[group] end
    -- a click that would order a crew while the seats cannot be written: refused with the reason (taking an order back still gives its hire back)
    function M.crew_preview(group, option)
        local r = crewModel.click(stateOf(group), option, ctxOf(group)).result
        local fixed = r.kind == 'ordered' and M.crew_fixed() or nil
        if fixed then return {kind = 'fixed', text = fixed, bad = true} end
        local said = sayResult(group, r, false)
        return {kind = r.kind, text = said.text, bad = said.bad}
    end
    local crewChosen = {}
    function M.set_crew(group, option)
        if not groups[group].options[option] then return {ok = false} end
        local r = crewModel.click(stateOf(group), option, ctxOf(group))
        local fixed = r.result.kind == 'ordered' and M.crew_fixed() or nil
        if fixed then
            notes[group] = {bad = true, text = fixed}
            message = fixed
            fire()
            return {ok = false, kind = 'fixed'}
        end
        setCrew(group, r.state)
        setGold(r.gold)
        notes[group] = sayResult(group, r.result, true)
        if r.result.kind == 'ordered' then crewChosen[group] = true end
        message = notes[group].text .. '.'
        fire()
        return {ok = r.result.kind == 'ordered' or r.result.kind == 'cancelled', kind = r.result.kind}
    end
    function M.crew_hint(g) return not crewChosen[g or 'rifles'] end
    function M.crew_chosen()
        local out = {}
        for k, v in pairs(crewChosen) do out[k] = v end
        return out
    end
    function M.set_crew_chosen_silently(v)
        crewChosen = {}
        if v == true then crewChosen = {rifles = true}
        elseif type(v) == 'table' then for k, x in pairs(v) do crewChosen[k] = x end end
    end
    -- the crew as plain data, in the order the groups got their state: {{group, standing, order = {option, paid} | nil}}
    function M.crew_snapshot()
        local out = {}
        for _, g in ipairs(crewKeys) do
            local st = crew[g]
            push(out, {group = g, standing = st.standing, order = st.order and {option = st.order.option, paid = st.order.paid} or nil})
        end
        return out
    end
    function M.set_crew_silently(saved)
        for _, st in ipairs(saved or {}) do
            local g = st.group
            if groups[g] and groups[g].options[st.standing] then
                local order = nil
                if st.order and groups[g].options[st.order.option] then order = {option = st.order.option, paid = tonumber(st.order.paid) or 0} end
                setCrew(g, {standing = st.standing, order = order})
            end
        end
    end
    -- a building that no longer stands takes its option away: the order with its gold, the standing crew without
    local function dropLocked()
        local said = {}
        for _, g in ipairs(copy(crewKeys)) do
            local r = crewModel.lose(stateOf(g), ctxOf(g))
            crew[g] = r.state
            setGold(r.gold)
            for _, l in ipairs(r.lost) do
                if l.kind == 'order' then push(said, 'заказ на ' .. nameOf(g, l.option) .. ' снят, ' .. num(l.back) .. ' золота вернулось')
                else push(said, nameOf(g, l.option) .. ' сошли с корабля, найм не возвращается') end
            end
            if #r.lost > 0 then notes[g] = nil end
        end
        return said
    end
    -- the same for a building gone without an event the model hears (the bridge, src/tww3_mtb_crew.lua: after a load, a battle, a turn start),
    -- told on the panel's line as the events tell it; true when some crew went
    function M.drop_locked()
        -- no force: the horde's slots cannot be read, nothing is decided (the bridge does the same, src/tww3_mtb_crew.lua B.lose)
        if not TREE or M.force_lost() then return false end
        local said = dropLocked()
        if #said > 0 then
            message = 'Постройки больше нет: ' .. join(said, '; ') .. '.'
            told(true)
            fire()
        end
        return #said > 0
    end
    -- what the ship has after a demolish of row, before it is done: the levels it takes, the crew places it closes, what of the crew goes (the
    -- rule of dropLocked: an order whose option closes comes back with its gold, a standing crew leaves without)
    -- (afterDismantles: the same for every dismantle of the turn at once, M.place_closing)
    local function afterDismantles(rows)
        local takes = {}
        for _, row in ipairs(rows) do for _, r in ipairs(takesOf(row)) do push(takes, r) end end
        local goneKeys = map(takes, function(r) return r.key end)
        local back = {}     -- a dismantle of one level (the page's step_down): the one below stands again
        for _, row in ipairs(rows) do
            local below = belowOf(row)
            if #takesOf(row) == 1 and below then push(back, below.key) end
        end
        local function standsAfter(r) return includes(back, r.key) or (stands(r) and not includes(goneKeys, r.key)) end
        local function opensAfter(g, o) return find((openers[g] or {})[o] or {}, standsAfter) ~= nil end
        local function placeAfter(g)
            local group = groups[g]
            if not group or not M.carried() then return false end
            if group.mount then return opensAfter(g, group.mount) end
            for _, o in ipairs(group.option_order) do
                if o ~= group.start and opensAfter(g, o) then return true end
            end
            return false
        end
        local places, said, nextOf, orderBack = {}, {}, {}, 0
        for _, g in ipairs(groupOrder) do
            local after = placeAfter(g)
            if M.crew_place(g) and not after then push(places, g) end
            local function open(o) return o == emptyOf(g) or (after and opensAfter(g, o)) end
            local st = stateOf(g)
            if st.order and st.order.option ~= emptyOf(g) and not open(st.order.option) then
                push(said, 'заказ на ' .. nameOf(g, st.order.option) .. ' снимут, ' .. num(st.order.paid) .. ' золота вернётся')
                orderBack = orderBack + st.order.paid
            end
            if st.standing ~= emptyOf(g) and not open(st.standing) then push(said, nameOf(g, st.standing) .. ' сойдут с корабля, найм не вернётся') end
            -- who stands there after the turn's start: the order if it stays open, else the standing crew if it does, else nobody
            if st.order and open(st.order.option) then nextOf[g] = st.order.option
            elseif open(st.standing) then nextOf[g] = st.standing
            else nextOf[g] = emptyOf(g) end
        end
        return {takes = takes, places = places, said = said, next = nextOf, back = orderBack}
    end
    local function afterDemolish(row) return afterDismantles({row}) end
    local quoted
    demolishSaid = function(row)
        local fx = afterDemolish(row)
        local back = M.refund(row.key)
        local s = goesText(fx.takes) .. '.'
        if back > 0 then s = s .. ' За снос вернётся ' .. num(back) .. ' золота.' end
        if #fx.places > 0 then
            s = s .. ' ' .. (#fx.places > 1 and 'Закроются места экипажа' or 'Закроется место экипажа') .. ' ' .. quoted(map(fx.places, M.place_name)) .. '.'
        end
        if #fx.said > 0 then s = s .. ' ' .. upper_first(join(fx.said, '; ')) .. '.' end
        return s
    end
    -- a building gone at the end of the turn (the adapter tells it at Malakai's turn start, before FactionTurnStart): its crew goes with it, the
    -- turn's line says so: every level that went, the crew places that closed, the crew that left
    local gone = {}
    local shipWas
    local shipNow
    local function goneText()
        if #gone == 0 then return nil end
        local said, places, back = {}, {}, 0
        for _, g in ipairs(gone) do
            for _, x in ipairs(g.said) do push(said, x) end
            for _, x in ipairs(g.places) do push(places, x) end
            back = back + g.refund
        end
        local s = 'Снесено: ' .. join(map(gone, function(g) return g.names end), ', ') .. '.'
        if back > 0 then s = s .. ' За снос вернулось ' .. num(back) .. ' золота.' end
        if #places > 0 then
            s = s .. ' ' .. (#places > 1 and 'Закрыты места экипажа' or 'Закрыто место экипажа') .. ' ' .. quoted(map(places, M.place_name)) .. '.'
        end
        if #said > 0 then s = s .. ' Постройки больше нет: ' .. join(said, '; ') .. '.' end
        return s
    end
    game.on('BuildingDemolished', function(ctx)
        local said = dropLocked()
        local row = M.level(ctx.key)
        -- the places it closed: open in the ship of the turn's end, closed now
        local now = shipNow()
        local was = shipWas or now
        local places = filter(was.places, function(g) return not includes(now.places, g) end)
        push(gone, {names = row and namesOf(takesOf(row)) or ('«' .. ctx.key .. '»'), places = places, said = said, refund = tonumber(ctx.refund) or 0})
        -- the baseline of the turn's news loses what went, and gains nothing: the game has already put this turn's completions in their slots (they
        -- are told after FactionTurnStart, run 20261115-012811), so a place they open is still news then
        shipWas = {parts = filter(was.parts, function(p) return includes(now.parts, p) end),
                   places = filter(was.places, function(g) return includes(now.places, g) end),
                   kinds = filter(was.kinds or {}, function(k) return includes(now.kinds, k) end)}
        message = goneText()
        told(false)
        fire()
    end)

    -- ---- what the buildings of a turn brought to the ship ----
    local function kindsNow(places)
        local out = {}
        for _, g in ipairs(places) do
            for _, o in ipairs(M.crew_options(g)) do if not o.empty and o.unlocked then push(out, g .. ':' .. o.key) end end
        end
        return out
    end
    function shipNow()
        local places = filter(groupOrder, function(g) return M.crew_place(g) end)
        return {parts = filter(partOrder, function(p) return M.stage(p) == 'ink' end), places = places, kinds = kindsNow(places)}
    end
    local function groupOf(kind) return smatch(kind, '^([^:]*)') end
    local news, unseen = nil, false
    function M.sync_ship() shipWas = shipNow() end
    function M.ship_news() if news and news.turn == game.turn() then return news end return nil end
    function M.ship_unseen() return unseen end
    function M.ship_seen() unseen = false end
    function M.news_snapshot()
        local n = nil
        if news then n = {turn = news.turn, built = copy(news.built), parts = copy(news.parts), places = copy(news.places), kinds = copy(news.kinds or {})} end
        return {news = n, unseen = unseen}
    end
    function M.set_news_silently(s)
        news = nil
        if s and s.news and type(s.news.built) == 'table' then
            news = {turn = s.news.turn, built = copy(s.news.built), parts = copy(s.news.parts or {}), places = copy(s.news.places or {}), kinds = copy(s.news.kinds or {})}
        end
        unseen = (s and truthy(s.unseen)) and true or false
    end
    function M.news_places()
        local n = M.ship_news()
        if not n then return {} end
        local out = {}
        for _, g in ipairs(n.places) do if not includes(out, g) then push(out, g) end end
        for _, k in ipairs(n.kinds or {}) do local g = groupOf(k); if not includes(out, g) then push(out, g) end end
        return out
    end
    local TAG = {rifles = 'Стрелки', cannons = 'Орудия', bombs = 'Бомбы', cupolas = 'Гнёзда', harpoon = 'Гарпун'}
    function M.place_name(g) return TAG[g] or (groups[g] and groups[g].name) or g end
    quoted = function(list) return join(map(list, function(s) return '«' .. s .. '»' end), ', ') end
    local NEW_KINDS = {
        rifles = function(l, one) return 'Для стрелков теперь ' .. (one and 'открыт отряд' or 'открыты отряды') .. ' ' .. l .. '.' end,
        cannons = function(l) return 'В порты теперь можно поставить ' .. l .. '.' end,
        bombs = function(l) return 'На стеллажи над люками теперь можно положить ' .. l .. '.' end,
        cupolas = function(l) return 'В гнёздах теперь доступны ' .. l .. '.' end,
        harpoon = function(l) return 'На нос шара теперь можно поставить ' .. l .. '.' end,
    }
    function M.new_kinds_text(g, names)
        if NEW_KINDS[g] then return NEW_KINDS[g](quoted(names), #names == 1) end
        return 'Новое для места «' .. M.place_name(g) .. '»: ' .. quoted(names) .. '.'
    end
    local function newsText(lost)
        lost = lost or {}
        local n, out = M.ship_news(), {}
        if n and #n.built > 0 then push(out, 'Построено: ' .. quoted(map(n.built, function(k) return M.level(k).name end)) .. '.') end
        if n and #n.places > 0 then
            local names = quoted(map(n.places, M.place_name))
            push(out, #n.places == 1 and ('Открыто место экипажа ' .. names .. '.') or ('Открыты места экипажа ' .. names .. '.'))
        end
        if n and #(n.kinds or {}) > 0 then
            local by, byOrder = {}, {}
            for _, k in ipairs(n.kinds) do
                local g, o = smatch(k, '^([^:]*):(.*)$')
                if not by[g] then by[g] = {}; push(byOrder, g) end
                push(by[g], groups[g].options[o].name)
            end
            for _, g in ipairs(byOrder) do push(out, M.new_kinds_text(g, by[g])) end
        end
        if #lost > 0 then push(out, 'Новый уровень этого не даёт: ' .. join(lost, '; ') .. '.') end
        if turnLine and turnLine.turn == game.turn() then push(out, turnLine.text) end
        local s = join(out, ' ')
        if s == '' then return nil end
        return s
    end

    game.on('MilitaryForceBuildingCompleteEvent', function(ctx)
        if not news or news.turn ~= game.turn() then news = {turn = game.turn(), built = {}, parts = {}, places = {}, kinds = {}} end
        news.kinds = news.kinds or {}
        push(news.built, ctx.building)
        -- a tree's next level that does not carry on what the level below opened: that crew is no longer open
        local lost = TREE and dropLocked() or {}
        local now = shipNow()
        local was = shipWas or now
        local parts_ = filter(now.parts, function(p) return not includes(was.parts, p) end)
        local places = filter(now.places, function(g) return not includes(was.places, g) end)
        local kinds = filter(now.kinds, function(k) return not includes(was.kinds or {}, k) and includes(was.places or {}, groupOf(k)) end)
        for _, p in ipairs(filter(parts_, function(p) return not includes(news.parts, p) end)) do push(news.parts, p) end
        for _, g in ipairs(filter(places, function(g) return not includes(news.places, g) end)) do push(news.places, g) end
        for _, k in ipairs(filter(kinds, function(k) return not includes(news.kinds, k) and not includes(news.places, groupOf(k)) end)) do push(news.kinds, k) end
        if #parts_ > 0 or #places > 0 or #kinds > 0 then unseen = true end
        shipWas = now
        message = newsText(lost)
        told(false)
        fire()
    end)
    -- the ship as it was when the player ended the turn: the turn's news are told against it (a script's building of the turn is no news)
    -- (without his force the slots read empty: the ship of the last turn he had one stays the baseline)
    game.on('FactionTurnEnd', function() if not M.force_lost() then shipWas = shipNow() end end)
    -- the one obvious first step of a fresh campaign: nothing built, nothing ordered, nothing said yet
    -- nothing can be ordered and points are what is missing: what the player waits for, in the game's words (local_ru: «Численность этой орды
    -- растет со временем»; the horde's growth makes the surplus: GrowthThresholdForPoint, TurnsUntilNextGrowthPoint). nil otherwise
    function M.waiting()
        local short = false
        for _, r in ipairs(levelList) do
            local st = M.status(r.key)
            if st.state == 'open' then return nil end
            if st.short then short = true end
        end
        if not short then return nil end
        local g = M.growth()
        if g and truthy(g.turns) then return 'Нечего заказать: не хватает ' .. M.POINTS .. ', следующая единица через ' .. turnsText(g.turns) .. '.' end
        return 'Нечего заказать: не хватает ' .. M.POINTS .. '.'
    end
    -- the part of the foot line that tells the player what to wait for (M.waiting, at the line's end): the panel never cuts it; '' when none
    function M.foot_tail()
        local msg = M.message() or M.first_step() or ''
        local w = M.waiting()
        if w and #msg >= #w and ssub(msg, #msg - #w + 1) == w then return w end
        return ''
    end
    -- a crew place that a dismantle ordered this turn closes at the turn's end: the «Экипаж» row's grey note (M.CLOSING) and the tag say so; '' when it stays
    M.CLOSING = 'Закроется в конце хода'
    local function goingTops()
        local tops = {}
        for _, r in ipairs(levelList) do
            if game.has_building(r.key) and going(r) then
                local t = goingTop(r)
                if not includes(tops, t) then push(tops, t) end
            end
        end
        return tops
    end
    function M.place_closing(g)
        local tops = goingTops()
        if #tops == 0 or not includes(afterDismantles(tops).places, g) then return '' end
        local takes = {}
        for _, t in ipairs(tops) do for _, r in ipairs(takesOf(t)) do push(takes, r) end end
        return M.CLOSING .. ': снос ' .. namesOf(takes) .. '.'
    end
    -- what the game gives back for a dismantle of a level when the building goes at the turn's end (the adapter reads the slot's
    -- DismantleRefundAmount; the data's rule: 0.6 of the level's create_cost); 0 when the game says nothing of it
    function M.refund(key)
        local row = M.level(key)
        if not row or not game.dismantle_refund then return 0 end
        return tonumber(game.dismantle_refund(row.key)) or 0
    end
    -- what the turn's end does to the treasury besides the faction's own income: the dismantles' refunds, the orders a dismantle cancels (their
    -- hire back), the crew's upkeep at the turn's start (the crew after the dismantles). The treasury's tooltip. {refund, back, upkeep, net}
    function M.turn_gold()
        local tops = goingTops()
        local fx = afterDismantles(tops)
        local refund = 0
        for _, r in ipairs(tops) do refund = refund + M.refund(r.key) end
        local upkeep = 0
        if crewPays() then
            if #tops > 0 then
                for _, g in ipairs(groupOrder) do upkeep = upkeep + upkeepOf(g, fx.next[g]) end
            else
                upkeep = M.crew_upkeep_next()
            end
        end
        return {refund = refund, back = fx.back, upkeep = upkeep, net = refund + fx.back - upkeep}
    end
    -- the game's own moments the panel gives way to, as the game's full-screen panels do (the adapter's blocker()): the panel cannot be opened
    -- then and closes itself when one comes. The reasons in the game's words where it has them. A plain event message ('event') is not one of
    -- them: the game's full-screen panels open over it (run 20261115-102045-crew_hire, B.2 stock), and so does this one ({ok, under = 'event'}: the
    -- screen hides the message while it is open; decided 27.11.2026). Without his force: refused with the reason (barge_buildings.js can_open)
    M.BLOCKED = {turn = 'Недоступно во время хода другой фракции.', battle = 'Недоступно, пока ведется битва.', dilemma = 'Сначала примите решение по дилемме.',
                 panel = 'Сначала закройте окно игры.', dialog = 'Сначала ответьте в окне игры.'}
    function M.can_open()
        local kind = game.blocker and game.blocker() or nil
        if kind and kind ~= 'event' then return {ok = false, kind = kind, why = M.BLOCKED[kind] or M.BLOCKED.panel} end
        local lost = M.force_lost()
        if lost then return {ok = false, kind = 'force', why = M.NO_FORCE[lost] or M.NO_FORCE.none} end
        if kind then return {ok = true, under = kind} end
        return {ok = true}
    end
    function M.first_step()
        if truthy(message) then return nil end
        for _, r in ipairs(levelList) do
            if game.has_building(r.key) or game.under_construction(r.key) ~= nil then return M.waiting() end
        end
        local first = find(levelList, function(r) return #M.missing(r.key) == 0 end)
        if not first then return nil end
        if M.status(first.key).state == 'open' then return 'Закажите первую постройку — «' .. first.name .. '».' end
        return 'Первая постройка — «' .. first.name .. '». ' .. M.reason(first.key)
    end
    game.on('FactionTurnStart', function()
        -- the orders go in, then the upkeep of what stands now is taken. Not while the seats cannot be written or Malakai has no force: the orders
        -- wait (their hire held, a click takes one back), nothing is paid
        local came = {}
        local held = (M.crew_fixed() or M.force_lost()) and true or false
        local waits = false
        for _, g in ipairs(copy(crewKeys)) do
            if crew[g].order and held then
                waits = true
            elseif crew[g].order then
                crew[g] = crewModel.turn(crew[g])
                notes[g] = nil
                if crew[g].standing == emptyOf(g) then push(came, M.crew_words(g).left)
                else push(came, nameOf(g, crew[g].standing) .. ' ' .. M.crew_words(g, crew[g].standing).came) end
            end
        end
        -- no upkeep while the crew cannot serve (Malakai on foot, the places not written: the adapter's crew_pays; the page's game has none)
        local upkeep = crewPays() and M.crew_upkeep() or 0
        setGold(game.treasury() - upkeep)
        local said = {}
        if #came > 0 then push(said, join(came, '; ')) end
        if upkeep ~= 0 then push(said, 'содержание экипажа: ' .. num(upkeep) .. ' золота') end
        local s = join(said, ', ')
        local parts = {}
        local g = goneText()
        if g then push(parts, g) end
        if s ~= '' then push(parts, upper_first(s) .. '.') end
        if waits and M.crew_fixed() then push(parts, M.CREW_WAITS) end
        local w = M.waiting()
        if w then push(parts, w) end
        message = #parts > 0 and join(parts, ' ') or nil
        gone = {}
        turnLine = message and {turn = game.turn(), text = message} or nil
        told(false)
        fire()
    end)
    M.sync_ship()
    return M
end

-- ---- the saved state (docs/design/port-to-game.md, 4.3): every value a string, for cm:set_saved_value ----
-- A small JSON for the values that are tables (the game keeps strings and numbers; tables are not proven). Byte for byte the same in the game
-- and in plain Lua: bytes cut and searched by the original string functions, the control bytes escaped through a table (gsub with a table:
-- the census), the keys of an object sorted byte by byte (table.sort's own order is the locale's strcoll), numbers by whole() / digits(v, 9).
-- The numbers saved: the hire paid for a waiting order, turn numbers, the panel's scroll (pixels; zoom 0.5 or 1): whole and far below 2^24.
-- The treasury is never saved (the game keeps it). A fraction is saved to 9 significant digits: the game's float32 comes back bit for bit.
-- Every byte as a one-byte string, cut out of a literal (the lexer's decimal escapes; no string.char)
local BYTES = '\0\1\2\3\4\5\6\7\8\9\10\11\12\13\14\15\16\17\18\19\20\21\22\23\24\25\26\27\28\29\30\31' ..
    ' !"#$%&\'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~\127' ..
    '\128\129\130\131\132\133\134\135\136\137\138\139\140\141\142\143\144\145\146\147\148\149\150\151\152\153\154\155\156\157\158\159' ..
    '\160\161\162\163\164\165\166\167\168\169\170\171\172\173\174\175\176\177\178\179\180\181\182\183\184\185\186\187\188\189\190\191' ..
    '\192\193\194\195\196\197\198\199\200\201\202\203\204\205\206\207\208\209\210\211\212\213\214\215\216\217\218\219\220\221\222\223' ..
    '\224\225\226\227\228\229\230\231\232\233\234\235\236\237\238\239\240\241\242\243\244\245\246\247\248\249\250\251\252\253\254\255'
local function byteStr(n) return ssub(BYTES, n + 1, n + 1) end
local ESC = {['"'] = '\\"', ['\\'] = '\\\\', ['\n'] = '\\n', ['\t'] = '\\t'}
for n = 0, 31 do
    if not ESC[byteStr(n)] then ESC[byteStr(n)] = sformat('\\u%04x', n) end
end
ESC[byteStr(127)] = '\\u007f'
local function esc(s)
    return (sgsub(s, '[%z\1-\31\127"\\]', ESC))
end
-- the byte order of two strings (string.byte: proven in the game by src/tww3_mtb_remote.lua)
local function byteLess(a, b)
    local n = #a < #b and #a or #b
    for i = 1, n do
        local x, y = sbyte(a, i), sbyte(b, i)
        if x ~= y then return x < y end
    end
    return #a < #b
end
local function encode(v)
    local t = type(v)
    if v == nil then return 'null' end
    if t == 'boolean' then return v and 'true' or 'false' end
    if t == 'number' then
        if v ~= v or v == 1 / 0 or v == -1 / 0 then error('cannot save the number ' .. tostring(v)) end
        if v == floor(v) then return whole(v) end
        return digits(v, 9)
    end
    if t == 'string' then return '"' .. esc(v) .. '"' end
    if t == 'table' then
        if v[1] ~= nil or next(v) == nil then
            local out = {}
            for i = 1, #v do out[i] = encode(v[i]) end
            return '[' .. table.concat(out, ',') .. ']'
        end
        local keys = {}
        for k in pairs(v) do keys[#keys + 1] = tostring(k) end
        table.sort(keys, byteLess)
        local out = {}
        for _, k in ipairs(keys) do out[#out + 1] = '"' .. esc(k) .. '":' .. encode(v[k]) end
        return '{' .. table.concat(out, ',') .. '}'
    end
    error('cannot save a ' .. t)
end
Ship.encode = encode

local function decode(s)
    local pos = 1
    local value
    local function ws() pos = sfind(s, '[^ \t\r\n]', pos) or (#s + 1) end
    local function fail(what) error('saved value: ' .. what .. ' at ' .. whole(pos) .. ' of ' .. ssub(s, 1, 60)) end
    local function str()
        local out = {}
        pos = pos + 1
        while true do
            local c = ssub(s, pos, pos)
            if c == '' then fail('unterminated string') end
            if c == '"' then pos = pos + 1; return table.concat(out) end
            if c == '\\' then
                local e = ssub(s, pos + 1, pos + 1)
                if e == 'n' then out[#out + 1] = '\n'; pos = pos + 2
                elseif e == 't' then out[#out + 1] = '\t'; pos = pos + 2
                elseif e == 'r' then out[#out + 1] = '\r'; pos = pos + 2
                elseif e == 'b' then out[#out + 1] = '\b'; pos = pos + 2
                elseif e == 'f' then out[#out + 1] = '\f'; pos = pos + 2
                elseif e == 'u' then
                    local n = tonumber(ssub(s, pos + 2, pos + 5), 16)
                    if not n then fail('bad \\u') end
                    if n < 0x80 then out[#out + 1] = byteStr(n)
                    elseif n < 0x800 then out[#out + 1] = byteStr(0xC0 + floor(n / 64)) .. byteStr(0x80 + n % 64)
                    else out[#out + 1] = byteStr(0xE0 + floor(n / 4096)) .. byteStr(0x80 + floor(n / 64) % 64) .. byteStr(0x80 + n % 64) end
                    pos = pos + 6
                else out[#out + 1] = e; pos = pos + 2 end
            else
                local j = sfind(s, '["\\]', pos) or (#s + 1)
                out[#out + 1] = ssub(s, pos, j - 1)
                pos = j
            end
        end
    end
    value = function()
        ws()
        local c = ssub(s, pos, pos)
        if c == '{' then
            local out = {}
            pos = pos + 1; ws()
            if ssub(s, pos, pos) == '}' then pos = pos + 1; return out end
            while true do
                ws()
                if ssub(s, pos, pos) ~= '"' then fail('a key') end
                local k = str()
                ws()
                if ssub(s, pos, pos) ~= ':' then fail('a colon') end
                pos = pos + 1
                out[k] = value()
                ws()
                local d = ssub(s, pos, pos)
                pos = pos + 1
                if d == '}' then return out end
                if d ~= ',' then fail('a comma') end
            end
        elseif c == '[' then
            local out = {}
            pos = pos + 1; ws()
            if ssub(s, pos, pos) == ']' then pos = pos + 1; return out end
            while true do
                out[#out + 1] = value()
                ws()
                local d = ssub(s, pos, pos)
                pos = pos + 1
                if d == ']' then return out end
                if d ~= ',' then fail('a comma') end
            end
        elseif c == '"' then return str()
        elseif ssub(s, pos, pos + 3) == 'true' then pos = pos + 4; return true
        elseif ssub(s, pos, pos + 4) == 'false' then pos = pos + 5; return false
        elseif ssub(s, pos, pos + 3) == 'null' then pos = pos + 4; return nil
        else
            local j = sfind(s, '[^%d%.eE+-]', pos) or (#s + 1)
            local n = tonumber(ssub(s, pos, j - 1))
            if not n then fail('a value') end
            pos = j
            return n
        end
    end
    local v = value()
    ws()
    if pos <= #s then fail('trailing text') end
    return v
end
Ship.decode = decode

-- The keys of the save (4.3). mtb_crew_<group>: {standing, order = {option, paid}} (an older save of the mod holds the standing option alone: read so);
-- mtb_crew_groups: the groups in the order they got a state (the order the turn's news names them in).
Ship.SAVE_KEYS = {'mtb_crew_groups', 'mtb_crew_chosen', 'mtb_ship_news', 'mtb_ship_unseen', 'mtb_ship_message', 'mtb_ship_turn_line', 'mtb_ship_report',
                  'mtb_malakai_side', 'mtb_malakai_side_chosen', 'mtb_ship_tab', 'mtb_ship_scroll'}

-- view: the panel's own {tab = string | nil, scroll = table | nil}
function Ship.save_state(M, view)
    view = view or {}
    local out = {}
    local names = {}
    for _, st in ipairs(M.crew_snapshot()) do
        names[#names + 1] = st.group
        out['mtb_crew_' .. st.group] = encode({standing = st.standing, order = st.order})
    end
    out.mtb_crew_groups = table.concat(names, ',')
    out.mtb_crew_chosen = encode(M.crew_chosen())
    local ship = M.news_snapshot()
    out.mtb_ship_news = ship.news and encode(ship.news) or ''
    out.mtb_ship_unseen = ship.unseen and '1' or '0'
    local msg = M.message_snapshot()
    out.mtb_ship_message = msg.text or ''
    out.mtb_ship_turn_line = msg.turn_line and encode(msg.turn_line) or ''
    out.mtb_ship_report = msg.report and encode(msg.report) or ''
    out.mtb_malakai_side = M.malakai_side()
    out.mtb_malakai_side_chosen = M.side_hint() and '0' or '1'
    out.mtb_ship_tab = view.tab or ''
    out.mtb_ship_scroll = view.scroll and encode(view.scroll) or ''
    return out
end

-- get(key) -> the saved string or nil (a fresh campaign). Restores M as the page's load does (web/js/main.js), then the ship is synced.
function Ship.load_state(M, get)
    local function s(k) local v = get(k); if v == nil then return nil end return tostring(v) end
    local function obj(k) local v = s(k); if v == nil or v == '' then return nil end return decode(v) end
    local side = s('mtb_malakai_side')
    if side and side ~= '' then M.set_side_silently(side) end
    M.set_side_chosen_silently(s('mtb_malakai_side_chosen') == '1')
    local order = {}
    local listed = s('mtb_crew_groups')
    if listed then
        for g in sgmatch(listed, '[^,]+') do order[#order + 1] = g end
    else
        for _, g in ipairs(M.group_order) do order[#order + 1] = g end
    end
    local crew = {}
    for _, g in ipairs(order) do
        local v = s('mtb_crew_' .. g)
        if v and v ~= '' then
            local st
            if ssub(v, 1, 1) == '{' then st = decode(v) else st = {standing = v} end
            crew[#crew + 1] = {group = g, standing = st.standing, order = st.order}
        end
    end
    M.set_crew_silently(crew)
    M.set_crew_chosen_silently(obj('mtb_crew_chosen') or {})
    M.set_news_silently({news = obj('mtb_ship_news'), unseen = s('mtb_ship_unseen') == '1'})
    M.set_message_silently({text = s('mtb_ship_message'), turn_line = obj('mtb_ship_turn_line'), report = obj('mtb_ship_report')})
    M.sync_ship()
    local tab = s('mtb_ship_tab')
    return {tab = (tab ~= '' and tab) or nil, scroll = obj('mtb_ship_scroll')}
end

return Ship
