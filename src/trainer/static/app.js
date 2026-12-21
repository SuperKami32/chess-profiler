// The trainer page. The server owns the rules and the judging: this file draws the view it is
// given, sends moves and button presses back, and never holds an answer itself.

import {Chessboard, COLOR, INPUT_EVENT_TYPE} from "./vendor/cm-chessboard/src/Chessboard.js"
import {Markers, MARKER_TYPE} from "./vendor/cm-chessboard/src/extensions/markers/Markers.js"
import {Arrows, ARROW_TYPE} from "./vendor/cm-chessboard/src/extensions/arrows/Arrows.js"
import {
    PromotionDialog, PROMOTION_DIALOG_RESULT_TYPE
} from "./vendor/cm-chessboard/src/extensions/promotion-dialog/PromotionDialog.js"

import {initIdeas, leave as leaveIdeas, routeFromHash, drawCard} from "./ideas.js"

const ASSETS = "/static/vendor/cm-chessboard/assets/"
const REDUCED_MOTION = window.matchMedia("(prefers-reduced-motion: reduce)").matches
const FILES = "abcdefgh"

const $ = (id) => document.getElementById(id)
const screens = {home: $("home"), drill: $("drill"), end: $("end"), ideas: $("ideas"), idea: $("idea")}

// What each button does. `primary` is the one clear next step.
const BUTTONS = {
    next: {label: "Next", primary: true},
    keep: {label: "Keep my move", primary: true},
    plan_keep: {label: "Keep my setup", primary: true},
    plan_react: {label: "React", primary: true},
    none: {label: "None", primary: true},
    retry: {label: "Try this part again", primary: true},
    hint: {label: "Hint"},
    answer: {label: "Show answer"},
    card: {label: "Method"},
    stop: {label: "Stop for now", quiet: true},
    skip: {label: "Skip for today", quiet: true},
}

let board = null
let view = null // the last view the server sent
let busy = false
let retryWith = null // what the "Try again" button repeats
let pendingFocus = null // the panel button that had focus when it was used

// --- Talking to the server ---

class Unreachable extends Error {}

async function request(path, body) {
    const options = body === undefined ? {} : {
        method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)
    }
    let response
    try {
        response = await fetch(path, options)
    } catch {
        throw new Unreachable()
    }
    let data = null
    try {
        data = await response.json()
    } catch { /* an empty or broken body */ }
    return {ok: response.ok, status: response.status, data}
}

// --- Screens ---

function show(name, hash) {
    for (const [key, el] of Object.entries(screens)) {
        el.hidden = key !== name
    }
    if (name !== "ideas" && name !== "idea") {
        leaveIdeas()
    }
    $("brand").setAttribute("aria-current", name === "home" ? "page" : "false")
    history.replaceState(null, "", hash ?? (name === "drill" ? "#practice" : location.pathname))
}

function announce(text) {
    $("announcer").textContent = ""
    window.setTimeout(() => { $("announcer").textContent = text }, 50)
}

function clearError() {
    $("error").hidden = true
    retryWith = null
}

function showError(text, retry) {
    $("error-text").textContent = text
    $("error").hidden = false
    retryWith = retry
}

// --- Home ---

async function loadHome() {
    clearError()
    view = null
    busy = false
    pendingFocus = null
    let result
    try {
        result = await request("/api/home")
    } catch {
        drawHomeError("Check that it is still running in the terminal, then try again.")
        return
    }
    if (!result.ok || !result.data?.session) {
        drawHomeError("The trainer had a problem loading this page. Try again in a moment.")
        return
    }
    drawHome(result.data)
    show("home")
}

function drawHomeError(text) {
    show("home")
    $("home-title").textContent = "Could not reach the trainer"
    $("new-games").textContent = text
    $("notices").replaceChildren()
    $("lessons").replaceChildren()
    $("session-note").textContent = ""
    $("progress-home").hidden = true
    $("start").hidden = false
    $("start").textContent = "Try again"
    $("start").dataset.state = "retry"
}

function drawHome(home) {
    $("home-title").textContent = "Today"
    $("start").hidden = false
    $("new-games").textContent = home.new_games
        ? `${home.new_games} new game${home.new_games === 1 ? "" : "s"} found` : ""
    const notices = $("notices")
    notices.replaceChildren(...home.notices.map((text) => Object.assign(document.createElement("li"), {textContent: text})))

    $("lessons").replaceChildren(...home.lessons.map((lesson) => {
        const item = document.createElement("li")
        const title = Object.assign(document.createElement("strong"), {textContent: lesson.title})
        const detail = Object.assign(document.createElement("span"), {textContent: lesson.detail})
        item.append(title, detail)
        return item
    }))

    const session = home.session
    const where = session.total ? `position ${session.index} of ${session.total}` : ""
    const labels = {
        start: ["Start today's practice", "About 12 minutes."],
        resume: ["Continue practice", `You stopped at ${where}.`],
        stopped: ["Carry on", `Your place is saved at ${where}.`],
        done: ["See today's summary", "Today's practice is done. New games add more for tomorrow."],
    }
    const [label, note] = labels[session.state]
    $("start").textContent = label
    $("start").dataset.state = session.state
    $("session-note").textContent = session.message && session.state !== "done"
        ? `${note} ${session.message}` : note
    drawProgress(home)
    drawCard(home.idea)
}

function drawProgress(home) {
    const rows = []
    const stats = home.progress
    if (stats) {
        // each measure shows its result since training began, or all games so far until it has one
        const measure = (key, name) => {
            const since = stats.since[key].chances > 0
            rows.push([since ? name : `${name} (all games so far)`, (since ? stats.since : stats.total)[key].text,
                `Before you started training: ${stats.baseline[key].text}`])
        }
        measure("mate_one", "Checkmates in one taken")
        measure("won_from_five", "Won games that were far ahead")
        const mistakes = (s) => s.big_mistakes.games
            ? `${(s.big_mistakes.count / s.big_mistakes.games).toFixed(1)} a game (${s.big_mistakes.count} in ${s.big_mistakes.games} games)`
            : "no games yet"
        const seen = stats.since.big_mistakes.games > 0 ? stats.since : stats.total
        rows.push([stats.since.big_mistakes.games > 0 ? "Big mistakes" : "Big mistakes (all games so far)",
            mistakes(seen), `Before you started training: ${mistakes(stats.baseline)}`])
        const seconds = (s) => s === null || s === undefined ? "no clock data" : `${Math.round(s)} seconds`
        const timed = seen.median_seconds_critical !== null || seen.median_seconds_quiet !== null ? seen : stats.total
        rows.push(["Thinking time per move", `${seconds(timed.median_seconds_critical)} on key moves, ${seconds(timed.median_seconds_quiet)} on quiet ones`,
            "Key moves are where a check or capture mattered. Slowing down there is the habit."])
    }
    const week = Object.values(home.counts.skills)
    const total = week.reduce((sum, s) => sum + s.total, 0)
    if (total) {
        rows.push(["Practice this week", `${week.reduce((sum, s) => sum + s.passed, 0)} of ${total} right`, ""])
    }
    const safety = home.counts.safety
    if (safety.answers) {
        rows.push(["Safety questions", `${safety.correct} of ${safety.answers} right`, ""])
    }
    if (safety.bad_moves) {
        rows.push(["Bad moves changed after the question", `${safety.corrected} of ${safety.bad_moves}`, ""])
    }
    const replay = home.counts.replay || {}
    if (replay.repeated) {
        rows.push(["Repeated mistakes fixed on the second try", `${replay.fixed} of ${replay.repeated}`, ""])
    }
    drawMonths(stats)
    $("progress-home").hidden = rows.length === 0
    $("progress-list").replaceChildren(...rows.flatMap(([name, value, note]) => {
        const dt = Object.assign(document.createElement("dt"), {textContent: name})
        const dd = document.createElement("dd")
        dd.append(Object.assign(document.createElement("span"), {textContent: value}))
        if (note) {
            dd.append(Object.assign(document.createElement("small"), {textContent: note}))
        }
        return [dt, dd]
    }))
}

function drawMonths(stats) {
    const months = stats ? Object.keys(stats.months).sort().reverse() : []
    $("months").hidden = months.length === 0
    $("months-list").replaceChildren(...months.map((month) => {
        const s = stats.months[month]
        const item = document.createElement("li")
        const mistakes = s.big_mistakes.games
            ? `${s.big_mistakes.count} big mistakes in ${s.big_mistakes.games} games` : "no games"
        item.textContent = `${month}: checkmates in one ${s.mate_one.text}; far-ahead games won ${s.won_from_five.text}; ${mistakes}`
        return item
    }))
}

async function startSession() {
    if ($("start").dataset.state === "retry") {
        return loadHome()
    }
    clearError()
    view = null // a fresh start: the first item is announced and focused
    try {
        const result = await request("/api/session", {})
        if (!result.ok) {
            throw new Error(result.data?.error || "The trainer could not start the session.")
        }
        render(result.data)
    } catch (e) {
        const text = e instanceof Unreachable ? unreachableText() : e.message
        show("home")
        $("session-note").textContent = text
    }
}

function unreachableText() {
    return "Could not reach the trainer. Check that it is still running in the terminal, then try again."
}

// --- Drawing a view ---

function render(next) {
    const previous = view
    view = next
    busy = false
    if (next.phase === "done") {
        drawEnd(next)
        show("end")
        $("end-title").focus({preventScroll: true})
        return
    }
    show("drill")
    const newItem = !previous || previous.index !== next.index
    drawPanel(next, newItem)
    drawBoard(next, !newItem)
    if (newItem) {
        announce(`${next.title}, ${next.index} of ${next.total}. ${next.prompt}`)
        $("prompt").focus({preventScroll: true})
    } else if (!next.message) {
        const reply = otherSideMove(previous, next)
        if (reply) {
            announce(reply)
        }
    }
}

const PIECE_NAMES = {k: "king", q: "queen", r: "rook", b: "bishop", n: "knight", p: "pawn"}

/** Words for the move the other side just made, for items where the server sends no message. */
function otherSideMove(previous, next) {
    if (!next.last_move || next.last_move === previous?.last_move) {
        return ""
    }
    const from = next.last_move.slice(0, 2)
    const to = next.last_move.slice(2, 4)
    const piece = readFen(next.fen).pieces[to]
    if (!piece || (piece === piece.toUpperCase()) === (next.orientation === "white")) {
        return "" // the player's own move
    }
    const name = PIECE_NAMES[piece.toLowerCase()]
    return `The other side played ${name} ${from} to ${to}.${Object.keys(next.legal).length ? " Your move." : ""}`
}

function drawPanel(v, newItem) {
    const dots = Array.from({length: v.total}, (_, i) => {
        const dot = document.createElement("i")
        dot.className = i + 1 < v.index ? "done" : i + 1 === v.index ? "now" : ""
        return dot
    })
    const label = Object.assign(document.createElement("span"), {textContent: `${v.title} · ${v.index} of ${v.total}`})
    const strip = Object.assign(document.createElement("span"), {className: "dots"})
    strip.setAttribute("aria-hidden", "true")
    strip.append(...dots)
    $("progress").replaceChildren(label, strip)
    $("source").textContent = v.source
    $("prompt").textContent = v.prompt
    const note = $("session-message")
    note.textContent = v.index === 1 && v.session_message ? v.session_message : ""
    note.hidden = !note.textContent

    const message = $("message")
    message.textContent = v.message || ""
    message.className = v.message ? `message tone-${v.tone}` : "message"
    if (newItem) {
        clearError()
    }

    const card = $("card")
    card.hidden = !v.card
    card.classList.toggle("opening", Boolean(v.card_link))
    $("card-title").textContent = v.card_title || "Method"
    $("card-link").hidden = !v.card_link
    if (v.card_link) {
        $("card-link").href = v.card_link
    }
    $("card-list").replaceChildren(...(v.card || []).map((line) => Object.assign(document.createElement("li"), {textContent: line})))

    const reveal = $("reveal")
    reveal.hidden = !v.reveal
    if (v.reveal) {
        const line = v.reveal.line_san.length > 1 ? `The line: ${v.reveal.line_san.join(" ")}` : ""
        const best = document.createElement("p")
        best.append("Best move: ", Object.assign(document.createElement("strong"), {textContent: v.reveal.san}))
        reveal.replaceChildren(best)
        if (line) {
            reveal.append(Object.assign(document.createElement("p"), {className: "quiet", textContent: line}))
        }
    }

    drawActions(v)
    $("typed").hidden = Object.keys(v.legal).length === 0
    $("typed-form").querySelector("button").disabled = false
}

function drawActions(v) {
    const last = v.index === v.total
    const buttons = v.actions.map((action) => {
        const spec = BUTTONS[action]
        const button = document.createElement("button")
        button.type = "button"
        button.dataset.action = action
        button.textContent = action === "next" && last ? "Finish"
            : action === "card" ? (v.card ? "Hide method" : "Method")
            : action === "keep" && v.held ? `Keep ${v.held}` : spec.label
        button.className = spec.primary ? "primary" : spec.quiet ? "quiet-button" : ""
        button.addEventListener("click", () => {
            pendingFocus = document.activeElement === button ? action : null
            return act(action)
        })
        return button
    })
    // the one clear step first, the small ones after it
    buttons.sort((a, b) => (b.className === "primary") - (a.className === "primary"))
    $("actions").replaceChildren(...buttons)
    if (pendingFocus !== null) { // keep keyboard focus in the panel when its buttons are redrawn
        (buttons.find((b) => b.dataset.action === pendingFocus) || buttons[0])?.focus({preventScroll: true})
        pendingFocus = null
    }
}

function drawEnd(v) {
    const [lead, ...rest] = (v.message || "").split(/(?<=\.)\s+/)
    $("end-title").textContent = lead.replace(/\.$/, "")
    $("end-message").textContent = rest.join(" ")
    const summary = $("end-summary")
    summary.hidden = !v.summary
    $("end-idea").hidden = !v.summary
    if (v.summary) {
        $("practised").replaceChildren(...v.summary.practised.map((row) => {
            const item = document.createElement("li")
            item.append(
                Object.assign(document.createElement("span"), {textContent: row.title}),
                Object.assign(document.createElement("b"), {textContent: `${row.passed} of ${row.total}`}),
            )
            return item
        }))
        const n = v.summary.tomorrow
        $("tomorrow").textContent = n
            ? `${n} position${n === 1 ? "" : "s"} will come back tomorrow.`
            : "Nothing is due tomorrow, so new games set the next practice."
        $("habit").textContent = v.summary.habit
    }
    announce(lead)
}

// --- The board ---

function colorOf(fen) {
    return fen.split(" ")[1] === "w" ? COLOR.white : COLOR.black
}

function ensureBoard(v) {
    if (board) {
        return
    }
    board = new Chessboard($("board"), {
        position: v.fen,
        orientation: v.orientation === "black" ? COLOR.black : COLOR.white,
        assetsUrl: ASSETS,
        style: {
            cssClass: "trainer", showCoordinates: true, borderType: "none",
            pieces: {file: "pieces/standard.svg"},
            animationDuration: REDUCED_MOTION ? 0 : 220,
        },
        extensions: [
            {class: Markers, props: {autoMarkers: MARKER_TYPE.frame}},
            {class: Arrows},
            {class: PromotionDialog, props: {language: "en"}},
        ],
    })
}

function drawBoard(v, animate) {
    ensureBoard(v)
    const orientation = v.orientation === "black" ? COLOR.black : COLOR.white
    if (board.getOrientation() !== orientation) {
        board.setOrientation(orientation, false)
    }
    $("board").dataset.fen = v.fen
    board.setPosition(v.fen, animate && !REDUCED_MOTION)
    board.removeMarkers()
    board.removeArrows()
    if (v.last_move) {
        board.addMarker(MARKER_TYPE.square, v.last_move.slice(0, 2))
        board.addMarker(MARKER_TYPE.square, v.last_move.slice(2, 4))
    }
    if (v.reveal) {
        board.addArrow(ARROW_TYPE.default, v.reveal.move.slice(0, 2), v.reveal.move.slice(2, 4))
    }
    board.disableMoveInput()
    if (Object.keys(v.legal).length) {
        board.enableMoveInput(onBoardInput, colorOf(v.fen))
    }
    $("board").setAttribute("aria-label", `Chess board, ${v.orientation} at the bottom. ${v.prompt}`)
}

function clearLegalMarkers() {
    board.removeMarkers(MARKER_TYPE.dot)
    board.removeMarkers(MARKER_TYPE.bevel)
}

function onBoardInput(event) {
    switch (event.type) {
        case INPUT_EVENT_TYPE.moveInputStarted: {
            const targets = view.legal[event.squareFrom]
            if (busy || !targets) {
                return false
            }
            for (const to of targets) {
                board.addMarker(board.getPiece(to) ? MARKER_TYPE.bevel : MARKER_TYPE.dot, to)
            }
            return true
        }
        case INPUT_EVENT_TYPE.validateMoveInput: {
            clearLegalMarkers()
            const targets = view.legal[event.squareFrom] || []
            if (!targets.includes(event.squareTo)) {
                return false
            }
            const key = event.squareFrom + event.squareTo
            if (view.promotions.includes(key)) {
                choosePromotionPiece(event, key)
            } else {
                sendMove(key)
            }
            return true
        }
        case INPUT_EVENT_TYPE.moveInputCanceled:
            clearLegalMarkers()
            return undefined
        default:
            return undefined
    }
}

function choosePromotionPiece(event, key) {
    busy = true
    for (const button of document.querySelectorAll("#actions button, #typed-form button")) {
        button.disabled = true // the dialog must be answered first
    }
    board.showPromotionDialog(event.squareTo, colorOf(view.fen), (result) => {
        if (result.type === PROMOTION_DIALOG_RESULT_TYPE.pieceSelected) {
            busy = false
            sendMove(key + result.piece.charAt(1))
        } else {
            render(view) // the pawn goes back and the buttons work again
        }
    })
}

// --- Actions ---

function setBusy(text) {
    busy = true
    const message = $("message")
    message.textContent = text
    message.className = "message tone-info"
    for (const button of document.querySelectorAll("#actions button, #typed-form button")) {
        button.disabled = true
    }
}

async function send(body) {
    const attempt = async () => {
        clearError()
        setBusy("Checking...")
        const sent = view
        let result
        try {
            result = await request("/api/session/act", {version: view.version, ...body})
        } catch (e) {
            if (view === sent) {
                fail(unreachableText(), attempt)
            }
            return
        }
        if (view !== sent) { // the player went home while this was running
            return
        }
        const {ok, status, data} = result
        if (ok) {
            render(data)
        } else if (data?.view) { // a refused or out-of-date request: show the server's board
            render(data.view)
            const text = status === 409 ? "This page was out of date, so it was refreshed. Try your move again." : data.error
            $("message").textContent = text
            $("message").className = "message tone-warn"
        } else {
            fail(`${data?.error || "Something went wrong."} Nothing was changed.`, attempt)
        }
    }
    await attempt()
}

function fail(text, retry) {
    busy = false
    render(view) // the board goes back to the saved position, never frozen
    showError(text, retry)
}

function sendMove(uci) {
    return send({action: view.phase === "safety" ? "safety" : "move", uci})
}

function act(action) {
    return send({action})
}

$("retry").addEventListener("click", () => retryWith?.())

// --- Typed moves ---

function readFen(fen) {
    const [placement, turn] = fen.split(" ")
    const pieces = {}
    placement.split("/").forEach((row, i) => {
        let file = 0
        for (const ch of row) {
            if (/\d/.test(ch)) {
                file += Number(ch)
            } else {
                pieces[FILES[file] + (8 - i)] = ch
                file += 1
            }
        }
    })
    return {pieces, turn}
}

/** Turns typed text (e2e4, Nf3, exd5, e8=Q, O-O) into a legal move of the view, or an error. */
function resolveTyped(raw, v) {
    const text = raw.trim()
    if (!text) {
        return {error: "Type a move first."}
    }
    const {pieces, turn} = readFen(v.fen)
    const finish = (from, to, promotion) => {
        if (!(v.legal[from] || []).includes(to)) {
            return {error: `${text} is not a legal move here.`}
        }
        if (v.promotions.includes(from + to)) {
            return promotion ? {uci: from + to + promotion}
                : {error: "Say which piece to promote to, for example e7e8q."}
        }
        return {uci: from + to}
    }

    const plain = text.replace(/[+#!?]/g, "")
    const coords = plain.toLowerCase().match(/^([a-h][1-8])[\s-]*x?([a-h][1-8])\s*=?([qrbn])?$/)
    if (coords) {
        return finish(coords[1], coords[2], coords[3])
    }
    const castle = plain.replace(/0/g, "O").toUpperCase().match(/^O-O(-O)?$/)
    if (castle) {
        const king = Object.keys(pieces).find((sq) => pieces[sq] === (turn === "w" ? "K" : "k"))
        return king ? finish(king, (castle[1] ? "c" : "g") + king[1]) : {error: "There is no king to castle with."}
    }

    const san = /^([KQRBN])?([a-h])?([1-8])?(x)?([a-h][1-8])(?:=?([QRBNqrbn]))?$/
    let parsed = plain.match(san)
    if (!parsed && /^[nrqk]/.test(plain)) { // "nf3" typed on a phone
        parsed = (plain[0].toUpperCase() + plain.slice(1)).match(san)
    }
    if (!parsed) {
        return {error: `I could not read "${text}". Try a move like Nf3, e2e4 or O-O.`}
    }
    const [, piece = "P", fromFile, fromRank, capture, to, promotion] = parsed
    const matches = Object.keys(v.legal).filter((from) => {
        const onSquare = pieces[from]
        return onSquare && onSquare.toUpperCase() === piece && v.legal[from].includes(to)
            && (!fromFile || from[0] === fromFile) && (!fromRank || from[1] === fromRank)
            && (piece !== "P" || capture || fromFile || from[0] === to[0])
    })
    if (!matches.length) {
        return {error: `${text} is not a legal move here.`}
    }
    if (matches.length > 1) {
        return {error: "More than one piece can make that move. Add its file or rank, like Nbd2."}
    }
    return finish(matches[0], to, promotion && promotion.toLowerCase())
}

$("typed-form").addEventListener("submit", (event) => {
    event.preventDefault()
    if (busy || !view) {
        return
    }
    const input = $("typed-input")
    const result = resolveTyped(input.value, view)
    if (result.error) {
        const message = $("message")
        message.textContent = result.error
        message.className = "message tone-warn"
        return
    }
    input.value = ""
    sendMove(result.uci)
})

// --- Start ---

$("start").addEventListener("click", startSession)
$("brand").addEventListener("click", loadHome)
$("back").addEventListener("click", loadHome)

initIdeas({request, show, announce, unreachableText, loadHome})

window.addEventListener("hashchange", async () => { // an idea address typed or followed while the page is open
    if (!(await routeFromHash(location.hash)) && !location.hash) {
        await loadHome()
    }
})

async function boot() {
    if (await routeFromHash(location.hash)) {
        return
    }
    if (location.hash === "#practice") { // a refresh in the middle of practice
        try {
            const result = await request("/api/session")
            if (result.ok && result.data.phase !== "done") {
                render(result.data)
                return
            }
        } catch { /* fall through to the home page, which says what is wrong */ }
    }
    await loadHome()
}

boot()
