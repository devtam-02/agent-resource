// Decides when the person should hear of the session: a prompt is finished, or something has waited for them.
// It knows nothing of the engine: the events come in as calls, the time as `after`, the result goes to
// `onDue(event, isOpen)`; for a wait, `isOpen()` tells whether it is still open.

const WAITS = {
  'permission prompt': 'permission',
  'sandbox request': 'permission',
  'worker request': 'permission',
  'input needed': 'question',
  'goal proposal': 'question',
  // 'dialog open' is a dialog the person opened: nothing waits for them.
}

const ENDS = { answer: 'done', refusal: 'done', error: 'error' }

// This call stays under way while the tools of its subagent run and ask.
const RUNS_A_SUBAGENT = 'Agent'

export function createWatch({ waitMs, backgroundLimitMs, after, onDue }) {
  let prompt = ''
  let state = { status: 'idle' }
  let ended = null // the end of the last turn, until it is reported or a new turn starts
  let timer = null
  const calls = new Set()

  const report = (kind, more, isOpen = () => true) =>
    onDue({ kind, prompt, answer: '', tool: null, stillRunning: false, ...more }, isOpen)

  const reportEnd = stillRunning => {
    const { kind, answer } = ended
    ended = null
    report(kind, { answer, stillRunning })
  }

  // With two calls under way the one that asks is not known, so none is named.
  const waitingTool = () => {
    const open = [...calls].filter(call => call.tool !== RUNS_A_SUBAGENT)
    return open.length === 1 ? open[0] : null
  }

  const stopTimer = () => {
    timer?.cancel()
    timer = null
  }

  const startTimer = (ms, fn) => {
    timer = after(ms, () => {
      timer = null
      fn()
    })
  }

  const settle = () => {
    stopTimer()
    if (state.status === 'waiting') {
      const kind = WAITS[state.waitingFor]
      const opened = state
      if (kind) startTimer(waitMs, () => report(kind, { tool: waitingTool() }, () => state === opened))
    } else if (ended && state.status === 'idle') {
      reportEnd(false)
    } else if (ended?.kind === 'done') {
      // The turn is over and the session still busy: a subagent runs in the background.
      startTimer(backgroundLimitMs, () => reportEnd(true))
    }
  }

  return {
    promptSubmitted(text) {
      prompt = text
    },
    turnStarted() {
      ended = null
      stopTimer()
    },
    // Returns what to call when the tool has ended.
    toolCalled(call) {
      calls.add(call)
      return () => calls.delete(call)
    },
    turnEnded({ reason, answer }) {
      const kind = ENDS[reason]
      ended = kind ? { kind, answer } : null
      settle()
    },
    stateChanged({ status, waitingFor }) {
      // `waiting` twice is a second wait: the engine folds "answered, then the next one opens" into it.
      if (status === state.status && status !== 'waiting') return
      state = { status, waitingFor }
      settle()
    },
    // Forgets the conversation. After /clear the session goes on, and so does the watch.
    dispose() {
      stopTimer()
      calls.clear()
      prompt = ''
      ended = null
      state = { status: 'idle' }
    },
  }
}
