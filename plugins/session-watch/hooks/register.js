// Tells the watch what the session does, and sends a message when one is due.
// Every hook passes its event on unchanged, and none waits for a message.
import { buildText, sentence } from './message.js'
import { isSwitchedOn, send } from './send.js'
import { createWatch } from './watch.js'

const atLeastOne = (value, fallback) => (Number.isFinite(value) && value >= 1 ? value : fallback)

const readOptions = (options = {}) => ({
  waitMs: atLeastOne(options.wait_seconds, 60) * 1000,
  backgroundLimitMs: atLeastOne(options.background_limit_minutes, 30) * 60_000,
  language: options.language || 'English',
  model: options.model || 'haiku',
})

const folderName = path => path.split(/[\\/]/).filter(Boolean).pop() ?? path

const pass = ($, e, next) => next(e)

// The end of background work wakes Claude with a prompt of its own; it belongs to the prompt before.
const isNewPrompt = e => !e.isMeta && e.origin?.kind !== 'task-notification'

async function deliver($, event, isOpen, { folder, language, model }) {
  if (!(await isSwitchedOn($))) return
  const words = await sentence($, event, { language, model })
  if (isOpen()) await send($, buildText({ folder, sentence: words, event }))
}

export function register(on, options) {
  const { waitMs, backgroundLimitMs, language, model } = readOptions(options)
  let watch = null // stays null in a headless session, where nobody is at the prompt

  on('session.start', ($, e, next) => {
    watch?.dispose()
    watch = null
    if (!e.isInteractive) return next(e)
    const folder = folderName(e.cwd)
    let hasFailed = false
    const failed = error => {
      if (hasFailed) return
      hasFailed = true
      $.ui.toast(`session-watch: a Telegram message was not sent (${error.message})`)
    }
    watch = createWatch({
      waitMs,
      backgroundLimitMs,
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
    if (e.agentId === undefined) watch?.turnEnded({ reason: e.reason, answer: e.answer })
    return next(e)
  }).catch(pass)

  on('tool.call', async ($, e, next) => {
    const ended = watch?.toolCalled({ tool: e.tool, description: e.description, question: e.questions?.[0]?.question })
    try {
      return await next(e)
    } finally {
      ended?.()
    }
  }).catch(pass)
}
