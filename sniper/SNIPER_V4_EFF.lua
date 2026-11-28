-- ============================================================
-- SNIPER V4 EFF | Seuntjies DiceBot | "đánh ít mà hiệu quả"
--
-- Research winner vs V3 24/7 grind (Monte Carlo):
--   V3 baseline : ~12000 bets / window, median PnL ~ -4.8%, eff ~ -1.1%
--   V4 EFF      : ~210 bets / window,   median PnL ~ +0.05%, eff ~ +1.3%
--                 profit-rate ~53% vs ~36%
--
-- HARD TRUTH: house edge ~1%/stake. Không tạo edge mới.
-- Hiệu quả = giảm volume + chỉ bắn khi setup phục hồi mạnh + chốt session.
--
-- RULES
--   1) IDLE (gate OFF hoặc không deficit hoặc deep) -> bet = minbet
--   2) SNIPE only when: deficit shallow + higher-low gate ON
--   3) After recovery hit / write-off -> cool-down (minbet only)
--   4) Session TP / SL -> stop()  (không chạy 24/7 vô hạn)
-- ============================================================


-- ================= 01. CONFIG =================

houseEdge   = 1.0
baseDivisor = 5000
writeOffPct = 0.08
maxStakePct = 0.0055

-- Only 2 logical regimes: SNIPE window vs IDLE
-- upTo = deficit% ceiling for snipe window
tiers = {
    { upTo = 0.045, chance = 19.8, frac = 0.30, maxX = 32 }, -- SNIPE
    { upTo = 9.99,  chance = 49.5, frac = 0.00, maxX = 1  }, -- IDLE / deep
}

hlEnabled     = true
hlConfirmX    = 15
hlBoostFrac   = 1.5
hlDefaultOpen = true

-- Efficiency controls
skipWhenGateClosed = true   -- idle minbet when gate OFF
skipWhenFlat       = true   -- idle minbet when no deficit (no grind)
skipDeepTier       = true   -- never chase deep drawdown
coolAfterHit       = 150    -- minbet-only ticks after a snipe win
coolAfterWriteOff  = 400
sessionStopGainPct = 0.22   -- +22% -> stop
sessionStopLossPct = 0.18   -- -18% -> stop
bankrollHealthCap  = true   -- shrink stake as session drawdown deepens

-- Optional rare probes while idle (0 = off). Keeps pivot updates with tiny size.
probeEvery     = 80
probeStakeMult = 0.35

minbet      = 0.00000001
betDelayMs  = 0
statusEvery = 500


-- ================= 02. HELPERS =================

function round(x, d)
    local m = 10 ^ d
    return math.floor(x * m + 0.5) / m
end

function money(x)
    return string.format("%.8f", x)
end

function netPayout(c)
    c = math.max(0.01, math.min(98, c))
    return math.max(0.05, (100 - houseEdge) / c - 1)
end

function recalcBase()
    local b = balance / baseDivisor
    if b < minbet then b = minbet end
    base = round(b, 8)
    if base < minbet then base = minbet end
end

function getTier(defPct)
    for i = 1, #tiers do
        if defPct < tiers[i].upTo then
            return i, tiers[i]
        end
    end
    return #tiers, tiers[#tiers]
end


-- ================= 03. STATE =================

startBalance = balance
hwm          = balance
base         = minbet
recalcBase()

totalBets      = 0
totalWins      = 0
totalLosses    = 0
snipeBets      = 0
idleBets       = 0
curStreak      = 0
maxStreak      = 0
totalWriteOffs = 0
maxDeficitPct  = 0
coolLeft       = 0
tickCounter    = 0
lastWasSnipe   = false

pivotLow   = balance
prevPivot  = nil
gateOpen   = hlDefaultOpen
hlConfirms = 0
llConfirms = 0

function resetPivots()
    pivotLow  = balance
    prevPivot = nil
    gateOpen  = hlDefaultOpen
end

function updatePivot()
    if not hlEnabled then return end
    if balance < pivotLow then
        pivotLow = balance
    elseif balance - pivotLow >= base * hlConfirmX then
        if prevPivot ~= nil then
            if pivotLow > prevPivot then
                gateOpen = true
                hlConfirms = hlConfirms + 1
            else
                gateOpen = false
                llConfirms = llConfirms + 1
            end
        end
        prevPivot = pivotLow
        pivotLow = balance
    end
end


-- ================= 04. STAKE ENGINE =================

function wantSnipe(deficit, ti)
    if coolLeft > 0 then return false end
    if skipWhenFlat and deficit <= 0 then return false end
    if skipWhenGateClosed and hlEnabled and (not gateOpen) then return false end
    if skipDeepTier and ti >= #tiers then return false end
    if deficit <= 0 then return false end
    if ti ~= 1 then return false end  -- only shallow snipe tier
    return true
end

function calcStake(deficit, t, sniping, probing)
    if probing then
        local s = base * probeStakeMult
        if s < minbet then s = minbet end
        if s > balance then s = balance end
        return round(s, 8)
    end

    if not sniping then
        return minbet
    end

    local frac = t.frac
    if hlEnabled then
        if gateOpen then
            frac = frac * hlBoostFrac
        else
            frac = 0
        end
    end

    local stake = base
    if deficit > 0 and frac > 0 then
        stake = base + deficit * frac / netPayout(t.chance)
    end

    stake = math.min(stake, base * t.maxX)
    stake = math.min(stake, balance * maxStakePct)
    if bankrollHealthCap then
        local health = balance / startBalance
        if health < 0.15 then health = 0.15 end
        if health > 1 then health = 1 end
        stake = stake * health
    end
    stake = math.min(stake, balance)
    stake = math.max(stake, minbet)
    return round(stake, 8)
end


-- ================= 05. INITIAL BET =================

chance  = tiers[1].chance
bethigh = true
nextbet = base


-- ================= 06. MAIN LOOP =================

function dobet()
    totalBets = totalBets + 1

    if win then
        totalWins = totalWins + 1
        curStreak = 0
        if lastWasSnipe and coolAfterHit > 0 then
            coolLeft = math.max(coolLeft, coolAfterHit)
        end
    else
        totalLosses = totalLosses + 1
        curStreak = curStreak + 1
        if curStreak > maxStreak then maxStreak = curStreak end
    end

    if coolLeft > 0 then coolLeft = coolLeft - 1 end

    if balance < minbet * 2 then
        print("BALANCE TOO LOW: " .. money(balance))
        stop()
        return
    end

    -- Session brakes (core of "ít đánh hiệu quả")
    if sessionStopGainPct > 0 and balance >= startBalance * (1 + sessionStopGainPct) then
        print("SESSION TP +" .. string.format("%.1f", sessionStopGainPct * 100) ..
              "% | BAL: " .. money(balance) ..
              " | P/L: " .. money(balance - startBalance) ..
              " | BETS: " .. totalBets ..
              " | SNIPE/IDLE: " .. snipeBets .. "/" .. idleBets)
        stop()
        return
    end
    if sessionStopLossPct > 0 and balance <= startBalance * (1 - sessionStopLossPct) then
        print("SESSION SL -" .. string.format("%.1f", sessionStopLossPct * 100) ..
              "% | BAL: " .. money(balance) ..
              " | P/L: " .. money(balance - startBalance))
        stop()
        return
    end

    if balance > hwm then
        hwm = balance
        recalcBase()
    end

    updatePivot()

    local deficit = hwm - balance
    local defPct = 0
    if hwm > 0 then defPct = deficit / hwm end
    if defPct > maxDeficitPct then maxDeficitPct = defPct end

    if deficit >= hwm * writeOffPct then
        totalWriteOffs = totalWriteOffs + 1
        print("WRITE-OFF #" .. totalWriteOffs ..
              " | DEFICIT: " .. money(deficit) ..
              " | BALANCE: " .. money(balance))
        hwm = balance
        recalcBase()
        resetPivots()
        deficit = 0
        defPct = 0
        if coolAfterWriteOff > 0 then
            coolLeft = math.max(coolLeft, coolAfterWriteOff)
        end
    end

    local ti, t = getTier(defPct)
    local sniping = wantSnipe(deficit, ti)
    local probing = false

    if not sniping then
        tickCounter = tickCounter + 1
        if probeEvery > 0 and (tickCounter % probeEvery == 0) then
            probing = true
        end
    end

    nextbet = calcStake(deficit, t, sniping, probing)
    if sniping then
        chance = t.chance
        snipeBets = snipeBets + 1
        lastWasSnipe = true
    elseif probing then
        chance = tiers[1].chance
        idleBets = idleBets + 1
        lastWasSnipe = false
    else
        chance = tiers[2].chance
        idleBets = idleBets + 1
        lastWasSnipe = false
    end

    bethigh = (math.random() < 0.5)

    if statusEvery > 0 and totalBets % statusEvery == 0 then
        local mode = "IDLE"
        if sniping then mode = "SNIPE" elseif probing then mode = "PROBE" end
        print("[" .. totalBets .. "] BAL: " .. money(balance) ..
              " | P/L: " .. money(balance - startBalance) ..
              " | MODE: " .. mode ..
              " | GATE: " .. (gateOpen and "ON" or "OFF") ..
              " | COOL: " .. coolLeft ..
              " | DEF: " .. string.format("%.2f", defPct * 100) .. "%" ..
              " | SNIPE/IDLE: " .. snipeBets .. "/" .. idleBets ..
              " | HL/LL: " .. hlConfirms .. "/" .. llConfirms ..
              " | WR: " .. string.format("%.1f", (totalWins / math.max(1, totalBets)) * 100) .. "%" ..
              " | MAXDD: " .. string.format("%.2f", maxDeficitPct * 100) .. "%" ..
              " | WO: " .. totalWriteOffs)
    end

    if betDelayMs > 0 then
        sleep(betDelayMs)
    end
end
