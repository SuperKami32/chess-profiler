// Idea mastery: the map of the seven ideas, today's block (lessons and the Know, Explain and Spot
// tests) and reading a lesson again. The server owns every rule and answer: this file draws the view
// it is given and sends moves and button presses back. It never holds an answer before the server
// has judged it.

import {Chessboard, COLOR, INPUT_EVENT_TYPE} from "./vendor/cm-chessboard/src/Chessboard.js"
import {Markers, MARKER_TYPE} from "./vendor/cm-chessboard/src/extensions/markers/Markers.js"
import {Arrows} from "./vendor/cm-chessboard/src/extensions/arrows/Arrows.js"
import {
    PromotionDialog, PROMOTION_DIALOG_RESULT_TYPE
} from "./vendor/cm-chessboard/src/extensions/promotion-dialog/PromotionDialog.js"

const ASSETS = "/static/vendor/cm-chessboard/assets/"
const REDUCED_MOTION = window.matchMedia("(prefers-reduced-motion: reduce)").matches
const $ = (id) => document.getElementById(id)

const BUTTONS = {
    next: {label: "Next", primary: true},
    back: {label: "Back"},
    try: {label: "Try your own move"},
    try_back: {label: "Back to the lesson", primary: true},
    continue: {label: "Continue", primary: true},
    stop: {label: "Stop for now", quiet: true},
}
const BUTTON_NAMES = {start: "Start", continue: "Continue", practice: "Practise", read: "Read lessons"}
const STATUS_CLASS = {not_started: "none", learning: "learning", passed: "passed", slipping: "slipping"}

let host = null // {request, show, announce, unreachableText, loadHome}
let board = null
let view = null // the last view the server sent
let busy = false
let reading = null // {key, way} while a lesson is read outside the block
let tryState = null // the read-only lesson's own try-your-own-move line
let revealIndex = 0
let clockTimer = null
let retryWith = null

export function initIdeas(h) {
    host = h
    $("ideas-link").addEventListener("click", (event) => {
        event.preventDefault()
        openMap()
    })
    $("idea-card-start").addEventListener("click", () => startBlock(null))
    $("end-idea").addEventListener("click", () => startBlock(null))
    $("idea-retry").addEventListener("click", () => retryWith?.())
    $("ideas-home").addEventListener("click", () => host.loadHome())
}

export function leave() {
    stopClock()
    dropBoard()
    view = null
    reading = null
    tryState = null
}

/** Opens the page a hash route names. Returns false when the hash is not an idea route. */
export async function routeFromHash(hash) {
    if (hash === "#/ideas") {
        await openMap()
        return true
    }
    if (hash === "#/block") {
        await resumeBlock()
        return true
    }
    const lesson = hash.match(/^#\/idea\/([a-z_]+)\/lesson\/([ABC])$/)
    if (lesson) {
        await openLesson(lesson[1], lesson[2], {pos: -1, ply: 0})
        return true
    }
    return false
}

// --- Home card ---

export function drawCard(card) {
    const section = $("idea-card")
    section.hidden = !card
    if (!card) {
        return
    }
    $("idea-card-text").textContent = card.next
    $("idea-card-note").textContent = card.done_today
        ? `Today's idea block is done. Come back tomorrow${card.tomorrow && card.tomorrow !== card.title ? `: next is ${card.tomorrow}` : ""}.`
        : `About ${card.minutes} minutes. ${card.status_title}.`
    const button = $("idea-card-start")
    button.textContent = card.done_today ? "See today's summary" : card.started ? "Continue" : "Start"
    button.dataset.idea = card.key
}

// --- The map ---

async function openMap() {
    leave()
    let result
    try {
        result = await host.request("/api/ideas")
    } catch {
        host.show("home")
        return
    }
    if (!result.ok) {
        host.show("home")
        return
    }
    drawMap(result.data)
    host.show("ideas", "#/ideas")
    $("ideas-title").focus({preventScroll: true})
}

function drawMap(data) {
    $("ideas-list").replaceChildren(...data.ideas.map((row) => {
        const item = document.createElement("li")
        item.className = "idea-row"
        item.dataset.idea = row.key
        const head = document.createElement("div")
        head.className = "idea-head"
        const title = Object.assign(document.createElement("h2"), {textContent: `${row.number}. ${row.title}`})
        const chip = Object.assign(document.createElement("span"), {
            className: `chip chip-${STATUS_CLASS[row.status]}`, textContent: row.status_title.toLowerCase()})
        head.append(title, chip)
        if (row.retest_is_due) {
            head.append(Object.assign(document.createElement("span"), {className: "note", textContent: "retest due"}))
        }
        if (row.resting_until) {
            head.append(Object.assign(document.createElement("span"), {className: "note", textContent: "resting"}))
        }
        item.append(head, Object.assign(document.createElement("p"), {className: "detail", textContent: row.detail}))
        if (row.ready) {
            item.append(Object.assign(document.createElement("p"), {className: "evidence quiet", textContent: row.evidence.primary}))
            if (row.evidence.second) {
                item.append(Object.assign(document.createElement("p"), {className: "evidence quiet", textContent: row.evidence.second}))
            }
        }
        if (row.spot_note) {
            item.append(Object.assign(document.createElement("p"), {className: "spot-note quiet", textContent: row.spot_note}))
        }
        const actions = document.createElement("div")
        actions.className = "actions"
        if (row.button) {
            const go = Object.assign(document.createElement("button"), {
                type: "button", className: row.button === "start" || row.button === "continue" ? "primary" : "",
                textContent: BUTTON_NAMES[row.button]})
            go.dataset.action = row.button
            go.addEventListener("click", () => startBlock(row.key))
            actions.append(go)
        }
        if (!row.ready) {
            actions.append(Object.assign(document.createElement("span"), {className: "note", textContent: "Not ready yet"}))
        } else if (!row.spot_available) {
            actions.append(Object.assign(document.createElement("span"), {className: "note", textContent: "Spot is not available for this idea"}))
        }
        for (const way of row.ways_read) {
            const lesson = row.lessons.find((l) => l.way === way)
            if (!lesson) {
                continue
            }
            const read = Object.assign(document.createElement("button"), {
                type: "button", className: "quiet-button", textContent: `Read lesson ${way}: ${lesson.title}`})
            read.addEventListener("click", () => openLesson(row.key, way, {pos: -1, ply: 0}))
            actions.append(read)
        }
        item.append(actions)
        return item
    }))
}

// --- The block ---

async function startBlock(idea) {
    leave()
    try {
        const result = await host.request("/api/idea/block", idea ? {idea} : {})
        if (!result.ok) {
            await showMapError(result.data?.error)
            return
        }
        render(result.data, true)
    } catch {
        await showMapError(host.unreachableText())
    }
}

async function resumeBlock() {
    leave()
    try {
        const result = await host.request("/api/idea/block")
        if (result.ok) {
            render(result.data, true)
            return
        }
    } catch { /* the home page says what is wrong */ }
    await host.loadHome()
}

async function showMapError(text) {
    await openMap()
    $("ideas-note").textContent = text || "That could not be started."
}

function stopClock() {
    if (clockTimer !== null) {
        window.clearInterval(clockTimer)
        clockTimer = null
    }
}

function render(next, fresh = false) {
    stopClock()
    const previous = view
    view = next
    busy = false
    revealIndex = 0
    host.show("idea", reading ? `#/idea/${reading.key}/lesson/${reading.way}` : "#/block")
    drawPanel(next)
    drawBoard(next)
    if (fresh || !previous || previous.screen !== next.screen || previous.prompt !== next.prompt) {
        host.announce(`${next.title}. ${next.prompt || ""}`)
        if (!pendingFocusKept()) {
            $("idea-prompt").focus({preventScroll: true})
        }
    }
    if (next.screen === "spot" && next.clock_seconds && !next.reveal) {
        startClock(next)
    }
}

let keepFocus = null
function pendingFocusKept() {
    const kept = keepFocus
    keepFocus = null
    return kept
}

function el(tag, props = {}, ...children) {
    const node = Object.assign(document.createElement(tag), props)
    node.append(...children)
    return node
}

function claimNode(claim) {
    const tag = claim.label === "coach" ? "Advice" : claim.label_text
    return el("p", {className: `claim label-${claim.label}`}, el("span", {className: "tag", textContent: tag}), " ", claim.text)
}

function drawPanel(v) {
    const idea = v.idea ? `${v.idea.title}` : ""
    $("idea-progress").textContent = [idea, v.step_label || v.position, v.plan?.length ? `Today: ${v.plan.join(", ")}` : ""]
        .filter(Boolean).join(" · ")
    $("idea-angle").textContent = [v.angle || v.side_note, v.repeat_note].filter(Boolean).join(" ")
    $("idea-prompt").textContent = v.prompt || v.title || ""
    $("idea-claims").replaceChildren(...(v.claims || []).map(claimNode))
    $("idea-role").textContent = v.role ? {good: "Good move", bad: "A mistake", reply: "Best reply"}[v.role] : ""
    $("idea-role").hidden = !v.role
    const message = $("idea-message")
    message.textContent = v.message || ""
    message.className = v.message ? `message tone-${v.tone}` : "message"
    if (!retryWith) {
        $("idea-error").hidden = true
    }
    drawOptions(v)
    drawReteach(v)
    drawReveal(v)
    drawResult(v)
    drawDone(v)
    drawClockShell(v)
    drawActions(v)
}

function drawOptions(v) {
    const box = $("idea-options")
    box.hidden = !v.options
    if (!v.options) {
        box.replaceChildren()
        $("idea-why").hidden = true
        return
    }
    const answered = Boolean(v.right_id)
    box.replaceChildren(...v.options.map((option) => {
        const button = el("button", {type: "button", className: "option"}, el("b", {textContent: option.id.toUpperCase()}), " ", option.text)
        button.dataset.option = option.id
        button.disabled = answered
        if (answered && option.id === v.right_id) {
            button.classList.add("right")
        } else if (answered && option.id === v.chosen_id) {
            button.classList.add("wrong")
        }
        button.addEventListener("click", () => send({action: "answer", option: option.id}))
        return button
    }))
    const why = $("idea-why")
    why.hidden = !answered
    if (answered) {
        why.replaceChildren(
            el("p", {}, el("strong", {textContent: v.correct ? "Why this is right: " : "Why that is wrong: "}), v.why),
            ...(v.correct ? [] : [el("p", {}, el("strong", {textContent: "The right answer: "}), v.right_text),
                                  el("p", {className: "quiet", textContent: v.right_why})]))
    }
}

function drawReteach(v) {
    const box = $("idea-reteach")
    const items = v.cursor && v.cursor.pos === -2 ? v.reteach : []
    box.hidden = !items.length
    box.replaceChildren(...items.map((item) => el("div", {className: "reteach-item"},
        el("p", {}, el("strong", {textContent: item.prompt})),
        el("p", {}, "Right answer: ", item.right),
        ...(item.why ? [el("p", {className: "quiet", textContent: item.why})] : []))))
}

function drawReveal(v) {
    const box = $("idea-reveal")
    box.hidden = !v.reveal
    if (!v.reveal) {
        box.replaceChildren()
        return
    }
    const r = v.reveal
    const text = r.line_san.length ? r.line_san.join(" ") : ""
    const step = (delta) => {
        revealIndex = Math.max(0, Math.min(r.fens.length - 1, revealIndex + delta))
        $("idea-board").dataset.fen = r.fens[revealIndex]
        const fen = r.fens[revealIndex]
        queueBoard(() => board.setPosition(fen, !REDUCED_MOTION))
        board.removeMarkers()
        $("reveal-where").textContent = revealIndex ? `After move ${revealIndex} of ${r.line_san.length}: ${r.line_san[revealIndex - 1]}` : "Start of the line"
    }
    const back = el("button", {type: "button", textContent: "Step back", id: "reveal-back"})
    const forward = el("button", {type: "button", textContent: "Step forward", id: "reveal-forward"})
    back.addEventListener("click", () => step(-1))
    forward.addEventListener("click", () => step(1))
    box.replaceChildren(
        el("p", {}, el("strong", {textContent: "The line: "}), text),
        ...(r.sentence ? [el("p", {textContent: r.sentence})] : []),
        el("p", {id: "reveal-where", className: "quiet", textContent: "Step through it on the board."}),
        el("div", {className: "actions"}, back, forward))
}

function drawResult(v) {
    const box = $("idea-result")
    box.hidden = !v.result
    if (!v.result) {
        box.replaceChildren()
        return
    }
    const r = v.result
    const heading = r.practice ? `Practice: ${r.score} of ${r.out_of}`
        : `${r.score} of ${r.out_of}: ${r.passed ? "Passed" : "Not yet"}`
    box.replaceChildren(
        el("h2", {textContent: heading}),
        el("p", {className: "quiet", textContent: `The pass mark is ${r.pass_mark} of ${r.out_of}${r.clock ? ` at ${r.clock} seconds each` : ""}.`}),
        el("ul", {className: "result-items"}, ...r.items.map((i) => el("li", {className: i.right ? "right" : "wrong"},
            `${i.n}. ${i.right ? "Right" : "Missed"}`, ...(i.seconds ? [` (${i.seconds} s)`] : []),
            ...(i.label ? [`: ${i.label}`] : [])))),
        ...(r.repeat_note ? [el("p", {className: "quiet", textContent: r.repeat_note})] : []),
        el("p", {className: "next", textContent: r.next}))
}

function drawDone(v) {
    const box = $("idea-done")
    box.hidden = !v.summary
    if (!v.summary) {
        box.replaceChildren()
        return
    }
    const s = v.summary
    box.replaceChildren(
        el("p", {textContent: `${s.idea}: ${s.status_title.toLowerCase()}. ${s.next}`}),
        el("ul", {className: "result-items"}, ...s.results.map((r) => el("li", {className: r.passed ? "right" : "wrong"},
            `${r.test[0].toUpperCase()}${r.test.slice(1)}: ${r.score} of ${r.out_of}${r.passed ? ", passed" : ", not yet"}`))),
        el("p", {className: "habit"}, el("span", {textContent: "For your next game"}), el("strong", {textContent: s.habit})))
}

function drawClockShell(v) {
    const live = v.screen === "spot" && v.clock_seconds && !v.reveal
    $("idea-clock").hidden = !live
    if (live) {
        $("idea-clock-bar").style.width = "100%"
        $("idea-clock-text").textContent = `${Math.ceil(v.remaining)} seconds`
    }
}

function startClock(v) {
    const deadline = performance.now() + v.remaining * 1000
    const total = v.clock_seconds
    const sent = v
    clockTimer = window.setInterval(() => {
        const left = Math.max(0, (deadline - performance.now()) / 1000)
        $("idea-clock-bar").style.width = `${(100 * left) / total}%`
        $("idea-clock-text").textContent = `${Math.ceil(left)} seconds`
        if (left <= 0) {
            stopClock()
            if (view === sent && !busy) {
                send({action: "timeout"})
            }
        }
    }, 100)
}

function drawActions(v) {
    const buttons = (v.actions || []).map((action) => {
        const spec = BUTTONS[action]
        const button = el("button", {
            type: "button", textContent: spec.label,
            className: spec.primary ? "primary" : spec.quiet ? "quiet-button" : ""})
        button.dataset.action = action
        button.addEventListener("click", () => {
            keepFocus = document.activeElement === button ? action : null
            return reading ? readingAction(action) : send({action})
        })
        return button
    })
    buttons.sort((a, b) => (b.className === "primary") - (a.className === "primary"))
    $("idea-actions").replaceChildren(...buttons)
    if (keepFocus) {
        (buttons.find((b) => b.dataset.action === keepFocus) || buttons[0])?.focus({preventScroll: true})
    }
}

// --- The board ---

function colorOf(fen) {
    return fen.split(" ")[1] === "w" ? COLOR.white : COLOR.black
}

function ensureBoard(v) {
    if (board) {
        return
    }
    board = new Chessboard($("idea-board"), {
        position: v.fen,
        orientation: v.orientation === "black" ? COLOR.black : COLOR.white,
        assetsUrl: ASSETS,
        style: {cssClass: "trainer", showCoordinates: true, borderType: "none",
                pieces: {file: "pieces/standard.svg"}, animationDuration: REDUCED_MOTION ? 0 : 220},
        extensions: [
            {class: Markers, props: {autoMarkers: MARKER_TYPE.frame}},
            {class: Arrows},
            {class: PromotionDialog, props: {language: "en"}},
        ],
    })
}

let drawToken = 0
let boardChain = Promise.resolve() // the board library takes one change at a time: overlapping turns and
// animations make it warn, so every change waits for the one before it

function queueBoard(task) {
    boardChain = boardChain.then(task).catch(() => {})
    return boardChain
}

/** Takes the board away. A board kept while it is hidden is resized to nothing and redrawn by its library, which
 * removes the pieces an animation in flight is still moving (and logs a warning for each). The next position that
 * needs a board gets a new one. */
function dropBoard() {
    drawToken++ // a change still waiting for the board is no longer wanted
    boardChain = Promise.resolve() // a change the destroyed board was animating never ends: do not wait for it
    if (board) {
        board.destroy()
        board = null
    }
}

function drawBoard(v) {
    $("idea-board-wrap").hidden = !v.fen
    if (!v.fen) {
        $("idea-board").removeAttribute("data-fen")
        dropBoard()
        return
    }
    ensureBoard(v)
    const orientation = v.orientation === "black" ? COLOR.black : COLOR.white
    const token = ++drawToken // move input is switched on only when the board has stopped moving: a piece picked up
    $("idea-board").dataset.fen = v.fen // while the position changes under it would be put back down
    $("idea-board").dataset.input = "off"
    queueBoard(async () => {
        await board.setPosition(board.getPosition(), false) // let the board finish a move it is still animating
        board.disableMoveInput()
        if (token !== drawToken) { // a newer view came while this one waited: it paints instead
            return
        }
        if (board.getOrientation() !== orientation) {
            await board.setOrientation(orientation, false)
        }
        if (v.prev_fen && !v.reveal && !REDUCED_MOTION) {
            // Spot: the opponent's move is played in front of you, once, when the puzzle appears
            await board.setPosition(v.prev_fen, false)
        }
        const moved = board.setPosition(v.fen, !REDUCED_MOTION)
        board.removeMarkers()
        if (v.last_move) {
            board.addMarker(MARKER_TYPE.square, v.last_move.slice(0, 2))
            board.addMarker(MARKER_TYPE.square, v.last_move.slice(2, 4))
        }
        for (const square of v.marks || []) {
            board.addMarker(MARKER_TYPE.circlePrimary, square)
        }
        await moved
        if (token === drawToken && Object.keys(v.legal || {}).length) {
            board.enableMoveInput(onBoardInput, colorOf(v.fen))
            $("idea-board").dataset.input = "on"
        }
    })
    $("idea-board").setAttribute("aria-label", `Chess board, ${v.orientation} at the bottom. ${v.prompt || ""}`)
}

function clearLegalMarkers() {
    board.removeMarkers(MARKER_TYPE.dot)
    board.removeMarkers(MARKER_TYPE.bevel)
}

function onBoardInput(event) {
    const v = view
    switch (event.type) {
        case INPUT_EVENT_TYPE.moveInputStarted: {
            const targets = v.legal[event.squareFrom]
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
            if (!(v.legal[event.squareFrom] || []).includes(event.squareTo)) {
                return false
            }
            const key = event.squareFrom + event.squareTo
            event.animate = false // the server answers next: the board must be still when a button is pressed
            if ((v.promotions || []).includes(key)) {
                choosePromotion(event, key, v)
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

function choosePromotion(event, key, v) {
    busy = true
    board.showPromotionDialog(event.squareTo, colorOf(v.fen), (result) => {
        if (result.type === PROMOTION_DIALOG_RESULT_TYPE.pieceSelected) {
            busy = false
            sendMove(key + result.piece.charAt(1))
        } else {
            busy = false
            render(view)
        }
    })
}

// --- Talking to the server ---

function setBusy(text) {
    busy = true
    const message = $("idea-message")
    message.textContent = text
    message.className = "message tone-info"
    for (const button of document.querySelectorAll("#idea-actions button, #idea-options button")) {
        button.disabled = true
    }
}

function sendMove(uci) {
    if (reading) {
        return readingTry(uci)
    }
    return send({action: view.try_active ? "try_move" : "move", uci})
}

async function send(body) {
    const attempt = async () => {
        retryWith = null
        $("idea-error").hidden = true
        setBusy("Checking...")
        const sent = view
        let result
        try {
            result = await host.request("/api/idea/block/act", {version: view.version, ...body})
        } catch {
            if (view === sent) {
                fail(host.unreachableText(), attempt)
            }
            return
        }
        if (view !== sent) {
            return
        }
        const {ok, status, data} = result
        if (ok) {
            render(data)
        } else if (data?.view) {
            render(data.view)
            $("idea-message").textContent = status === 409
                ? "This page was out of date, so it was refreshed. Try again." : data.error
            $("idea-message").className = "message tone-warn"
        } else {
            fail(`${data?.error || "Something went wrong."} Nothing was changed.`, attempt)
        }
    }
    await attempt()
}

function fail(text, retry) {
    busy = false
    render(view)
    retryWith = retry
    $("idea-error-text").textContent = text
    $("idea-error").hidden = false
}

// --- Reading a lesson outside the block ---

async function openLesson(key, way, cursor) {
    leave()
    reading = {key, way}
    await loadLesson(cursor)
}

async function loadLesson(cursor) {
    let result
    try {
        result = await host.request(`/api/idea/${reading.key}/lesson/${reading.way}?pos=${cursor.pos}&ply=${cursor.ply}`)
    } catch {
        reading = null
        host.show("home")
        return
    }
    if (!result.ok) {
        reading = null
        await openMap()
        return
    }
    tryState = null
    const data = result.data
    data.version = 0
    render({...data, idea: {key: reading.key, title: data.title.split(":")[0]}}, true)
}

async function readingAction(action) {
    if (action === "stop") {
        reading = null
        await openMap()
    } else if (action === "next" || action === "back") {
        await loadLesson(view[action])
    } else if (action === "try") {
        const {legal, promotions} = view.try
        tryState = {start: view.fen, moves: [], fen: view.fen}
        view = {...view, actions: ["try_back"], message: "", tone: "info", try_active: true, claims: [],
            prompt: "Try your own move: play any move and see whether it holds.", legal, promotions}
        render(view)
    } else if (action === "try_back") {
        await loadLesson(view.cursor)
    }
}

async function readingTry(uci) {
    setBusy("Checking...")
    let result
    try {
        result = await host.request("/api/idea/try", {fen: tryState.start, moves: tryState.moves, uci})
    } catch {
        busy = false
        $("idea-message").textContent = host.unreachableText()
        return
    }
    busy = false
    if (!result.ok) {
        $("idea-message").textContent = result.data?.error || "That did not work."
        $("idea-message").className = "message tone-warn"
        render(view)
        return
    }
    const out = result.data
    tryState = {start: tryState.start, moves: out.moves, fen: out.fen}
    view = {...view, fen: out.fen, last_move: out.last_move, message: out.message, tone: out.tone,
        legal: out.legal, promotions: out.promotions}
    render(view)
}
