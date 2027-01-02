// Tells the watch what the session does, and sends a message when one is due.
// Every hook passes its event on unchanged, and none waits for a message.
import { buildText, details } from './message.js'
import { isSwitchedOn, send } from './send.js'
import { createWatch } from './watch.js'

const atLeast = (least, value, fallback) => (Number.isFinite(value) && value >= least ? value : fallback)

const readOptions = (options = {}) => ({
  waitMs: atLeast(1, options.wait_seconds, 60) * 1000,
  backgroundLimitMs: atLeast(1, options.background_limit_minutes, 30) * 60_000,
  minWorkMs: atLeast(0, options.finished_after_minutes, 5) * 60_000,
  language: options.language || 'English',
  model: options.model || 'haiku',
})

const lastPart = path => path.split(/[\\/]/).filter(Boolean).pop() ?? path

// In these tools `description` is a label of the call. Elsewhere it can be the content, such as the text of a ticket.
const HAS_LABEL = new Set(['Bash', 'PowerShell', 'Agent', 'Monitor'])

const pass = ($, e, next) => next(e)

// The end of background work wakes Claude with a prompt of its own; it belongs to the prompt before.
const isNewPrompt = e => !e.isMeta && e.origin?.kind !== 'task-notification'

async function deliver($, event, isOpen, { folder, language, model }) {
  if (!(await isSwitchedOn($))) return
  const known = await details($, event, { language, model })
  if (isOpen()) await send($, buildText({ folder, details: known, event }))
}

export function register(on, options) {
  const { waitMs, backgroundLimitMs, minWorkMs, language, model } = readOptions(options)
  let watch = null // stays null in a headless session, where nobody is at the prompt

  on('session.start', ($, e, next) => {
    watch?.dispose()
    watch = null
    if (!e.isInteractive) return next(e)
    const folder = lastPart(e.cwd)
    let hasFailed = false
    const failed = error => {
      if (hasFailed) return
      hasFailed = true
      $.ui.toast(`session-watch: a Telegram message was not sent (${error.message})`)
    }
    watch = createWatch({
      waitMs,
      backgroundLimitMs,
      minWorkMs,
      after: (ms, fn) => $.clock.after(ms, fn),
      onDue: (event, isOpen) => {
        deliver($, event, isOpen, { folder, language, model }).catch(failed)
      },
    })
    return next(e)
  }).catch(pass)

  on('session.end', ($, e, next) => {
    watch?.dispose()
    return next(e)
  }).catch(pass)

  on('session.state', ($, e, next) => {
    watch?.stateChanged(e)
    return next(e)
  }).catch(pass)

  on('prompt.submit', ($, e, next) => {
    if (isNewPrompt(e)) watch?.promptSubmitted(e.text)
    return next(e)
  }).catch(pass)

  on('turn.start', ($, e, next) => {
    if (e.agentId === undefined) watch?.turnStarted()
    return next(e)
  }).catch(pass)

  on('turn.complete', ($, e, next) => {
    if (e.agentId === undefined) watch?.turnEnded({ reason: e.reason })
    return next(e)
  }).catch(pass)

  on('tool.call', async ($, e, next) => {
    const ended = watch?.toolCalled({
      tool: e.tool,
      description: HAS_LABEL.has(e.tool) ? e.description : undefined,
      file: typeof e.file_path === 'string' ? lastPart(e.file_path) : undefined,
      question: e.tool === 'AskUserQuestion' ? e.questions?.[0]?.question : undefined,
    })
    try {
      return await next(e)
    } finally {
      ended?.()
    }
  }).catch(pass)
}
