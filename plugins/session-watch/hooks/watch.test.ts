import { describe, expect, test } from 'claude-code/testing'
import { createWatch } from './watch.js'

const WAIT = 60_000
const LIMIT = 1_800_000
const LONG = 300_000
const PERMISSION = { status: 'waiting', waitingFor: 'permission prompt' }
const BUSY = { status: 'busy' }
const IDLE = { status: 'idle' }

// A watch on a clock that moves only by hand; what it reports is in `due`.
const setUp = (minWorkMs = LONG) => {
  let now = 0
  let timers: { at: number; fn: () => void }[] = []
  const due: any[] = []
  const open: (() => boolean)[] = []
  const after = (ms: number, fn: () => void) => {
    const timer = { at: now + ms, fn }
    timers.push(timer)
    return { cancel: () => { timers = timers.filter(t => t !== timer) } }
  }
  const advance = (ms: number) => {
    now += ms
    const ready = timers.filter(t => t.at <= now)
    timers = timers.filter(t => t.at > now)
    ready.forEach(t => t.fn())
  }
  const onDue = (event: any, isOpen: () => boolean) => {
    due.push(event)
    open.push(isOpen)
  }
  const watch = createWatch({ waitMs: WAIT, backgroundLimitMs: LIMIT, minWorkMs, after, onDue })
  // A turn takes long enough to be reported, unless the test says how long it takes.
  const turn = (reason = 'answer', ms = LONG) => {
    watch.turnStarted()
    advance(ms)
    watch.turnEnded({ reason })
  }
  const begin = () => {
    watch.stateChanged(BUSY)
    watch.promptSubmitted('write the plan')
  }
  return { watch, due, open, advance, turn, begin }
}

describe('a finished prompt', () => {
  test('finished: one message at once', () => {
    const { watch, due, turn, begin } = setUp()
    begin()
    turn()
    watch.stateChanged(IDLE)
    expect(due).toEqual([{
      kind: 'done', prompt: 'write the plan', earlier: [], activity: [], tool: null, stillRunning: false,
    }])
  })

  test('idle twice: still one message', () => {
    const { watch, due, turn, begin } = setUp()
    begin()
    turn()
    watch.stateChanged(IDLE)
    watch.stateChanged(IDLE)
    expect(due.length).toBe(1)
  })

  test('the state is idle before the turn is reported as ended: one message', () => {
    const { watch, due, advance, begin } = setUp()
    begin()
    watch.turnStarted()
    advance(LONG)
    watch.stateChanged(IDLE)
    watch.turnEnded({ reason: 'answer' })
    expect(due.length).toBe(1)
  })

  test('a hook makes Claude go on: one message', () => {
    const { watch, due, turn, begin } = setUp()
    begin()
    turn()
    turn()
    watch.stateChanged(IDLE)
    expect(due.length).toBe(1)
  })

  test('refused: done', () => {
    const { watch, due, turn, begin } = setUp()
    begin()
    turn('refusal')
    watch.stateChanged(IDLE)
    expect(due[0].kind).toBe('done')
  })

  test('interrupted: none', () => {
    const { watch, due, advance, turn, begin } = setUp()
    begin()
    turn('aborted')
    watch.stateChanged(IDLE)
    advance(LIMIT)
    expect(due).toEqual([])
  })

  test('error: reported', () => {
    const { watch, due, turn, begin } = setUp()
    begin()
    turn('error')
    watch.stateChanged(IDLE)
    expect(due[0].kind).toBe('error')
  })
})

describe('how long a prompt took', () => {
  test('finished just before 5 minutes: none', () => {
    const { watch, due, advance, turn, begin } = setUp()
    begin()
    turn('answer', LONG - 1)
    watch.stateChanged(IDLE)
    advance(LIMIT)
    expect(due).toEqual([])
  })

  test('an error is reported however short the prompt was', () => {
    const { watch, due, turn, begin } = setUp()
    begin()
    turn('error', 1000)
    watch.stateChanged(IDLE)
    expect(due.map(d => d.kind)).toEqual(['error'])
  })

  test('each prompt is measured by itself', () => {
    const { watch, due, turn, begin } = setUp()
    begin()
    turn()
    watch.stateChanged(IDLE)
    begin()
    turn('answer', 1000)
    watch.stateChanged(IDLE)
    expect(due.length).toBe(1)
  })

  test('the time between two prompts does not count', () => {
    const { watch, due, advance, turn, begin } = setUp()
    begin()
    turn('answer', 1000)
    watch.stateChanged(IDLE)
    advance(LONG)
    begin()
    turn('answer', 1000)
    watch.stateChanged(IDLE)
    expect(due).toEqual([])
  })

  test('a prompt typed while Claude works does not start the time again', () => {
    const { watch, due, advance, begin } = setUp()
    begin()
    watch.turnStarted()
    advance(LONG - 1000)
    watch.promptSubmitted('and the summary')
    advance(1000)
    watch.turnEnded({ reason: 'answer' })
    watch.stateChanged(IDLE)
    expect(due.map(d => d.prompt)).toEqual(['and the summary'])
  })

  test('an interrupted prompt: the next one starts the time again', () => {
    const { watch, due, turn, begin } = setUp()
    begin()
    turn('aborted')
    watch.stateChanged(IDLE)
    begin()
    turn('answer', 1000)
    watch.stateChanged(IDLE)
    expect(due).toEqual([])
  })

  test('a prompt typed after "still running" does not start the time again', () => {
    const { watch, due, advance, turn, begin } = setUp()
    begin()
    turn('answer', 60_000)
    advance(LIMIT)
    watch.promptSubmitted('status?')
    turn('answer', 1000)
    watch.stateChanged(IDLE)
    expect(due.map(d => [d.prompt, d.stillRunning])).toEqual([['write the plan', true], ['status?', false]])
  })

  test('interrupted while a subagent runs on: the next prompt does not start the time again', () => {
    const { watch, due, advance, turn, begin } = setUp()
    begin()
    turn('aborted', LONG - 1000)
    watch.promptSubmitted('go on')
    turn('answer', 1000)
    watch.stateChanged(IDLE)
    expect(due.map(d => d.prompt)).toEqual(['go on'])
  })

  test('a limit of 0: every finished prompt is reported', () => {
    const { watch, due, turn, begin } = setUp(0)
    begin()
    turn('answer', 0)
    watch.stateChanged(IDLE)
    expect(due.length).toBe(1)
  })
})

describe('what is being worked on', () => {
  test('the two prompts before this one are given, the older ones not', () => {
    const { watch, due, turn } = setUp()
    for (const text of ['one', 'two', 'three', 'go on']) watch.promptSubmitted(text)
    turn()
    watch.stateChanged(IDLE)
    expect(due[0]).toMatchObject({ prompt: 'go on', earlier: ['two', 'three'] })
  })

  test('the prompt that started the work is given, however many were typed since', () => {
    const { watch, due, turn, begin } = setUp()
    begin()
    watch.turnStarted()
    for (const text of ['yes', 'port 3000', 'fix the typo']) watch.promptSubmitted(text)
    turn()
    watch.stateChanged(IDLE)
    expect(due[0]).toMatchObject({ prompt: 'fix the typo', earlier: ['write the plan', 'yes', 'port 3000'] })
  })

  test('the last five tool calls of this prompt', () => {
    const { watch, due, turn, begin } = setUp()
    begin()
    watch.toolCalled({ tool: 'Bash', description: 'Old work' })()
    begin()
    for (const n of [1, 2, 3, 4]) watch.toolCalled({ tool: 'Bash', description: `Step ${n}` })()
    watch.toolCalled({ tool: 'Edit', file: 'plan.md' })()
    watch.toolCalled({ tool: 'WebSearch' })()
    turn()
    watch.stateChanged(IDLE)
    expect(due[0].activity).toEqual(['Step 2', 'Step 3', 'Step 4', 'Edit plan.md', 'WebSearch'])
  })

  test('disposed: nothing of the old conversation is left', () => {
    const { watch, due, turn, begin } = setUp()
    begin()
    watch.toolCalled({ tool: 'Bash', description: 'Old work' })()
    watch.dispose()
    watch.promptSubmitted('new')
    turn()
    watch.stateChanged(IDLE)
    expect(due[0]).toMatchObject({ prompt: 'new', earlier: [], activity: [] })
  })
})

describe('background work', () => {
  test('subagent: nothing at first, one after it ended', () => {
    const { watch, due, advance, turn, begin } = setUp()
    begin()
    turn('answer', 1000)
    advance(LONG)
    expect(due).toEqual([])
    turn('answer', 1000)
    watch.stateChanged(IDLE)
    advance(LIMIT)
    expect(due.map(d => d.prompt)).toEqual(['write the plan'])
  })

  test('subagent past the limit: one message, and one more after its end', () => {
    const { watch, due, advance, turn, begin } = setUp()
    begin()
    turn()
    advance(LIMIT - 1)
    expect(due).toEqual([])
    advance(1)
    expect(due[0]).toMatchObject({ kind: 'done', stillRunning: true })
    turn()
    watch.stateChanged(IDLE)
    expect(due[1]).toMatchObject({ kind: 'done', stillRunning: false })
    expect(due.length).toBe(2)
  })

  test('subagent asks for a permission: the limit starts again after the answer', () => {
    const { watch, due, advance, turn, begin } = setUp()
    begin()
    turn()
    watch.stateChanged(PERMISSION)
    advance(10_000)
    watch.stateChanged(BUSY)
    advance(LIMIT)
    expect(due.map(d => d.stillRunning)).toEqual([true])
  })

  test('background script: one message now, one after its end', () => {
    const { watch, due, turn, begin } = setUp()
    begin()
    turn()
    watch.stateChanged(IDLE)
    expect(due.length).toBe(1)
    watch.stateChanged(BUSY)
    turn()
    watch.stateChanged(IDLE)
    expect(due.map(d => d.prompt)).toEqual(['write the plan', 'write the plan'])
  })
})

describe('waiting for the person', () => {
  test('permission open 60 s', () => {
    const { watch, due, advance, begin } = setUp()
    begin()
    watch.stateChanged(PERMISSION)
    advance(59_999)
    expect(due).toEqual([])
    advance(1)
    expect(due[0].kind).toBe('permission')
    advance(WAIT)
    expect(due.length).toBe(1)
  })

  test('a reported wait is open until the state changes', () => {
    const { watch, open, advance, begin } = setUp()
    begin()
    watch.stateChanged(PERMISSION)
    advance(WAIT)
    expect(open[0]()).toBe(true)
    watch.stateChanged(BUSY)
    watch.stateChanged(PERMISSION)
    expect(open[0]()).toBe(false)
  })

  // The engine folds a burst of changes: answered, then the next one opens, can arrive as `waiting` twice.
  test('waiting reported again is a new wait: the 60 s start again', () => {
    const { watch, due, open, advance, begin } = setUp()
    begin()
    watch.stateChanged(PERMISSION)
    advance(50_000)
    watch.stateChanged(PERMISSION)
    advance(50_000)
    expect(due).toEqual([])
    advance(10_000)
    expect(due.length).toBe(1)
    watch.stateChanged(PERMISSION)
    expect(open[0]()).toBe(false)
  })

  test('permission answered after 59 s: none', () => {
    const { watch, due, advance, begin } = setUp()
    begin()
    watch.stateChanged(PERMISSION)
    advance(59_000)
    watch.stateChanged(BUSY)
    advance(WAIT)
    expect(due).toEqual([])
  })

  test('second permission starts the 60 s again', () => {
    const { watch, due, advance, begin } = setUp()
    begin()
    watch.stateChanged(PERMISSION)
    advance(40_000)
    watch.stateChanged(BUSY)
    watch.stateChanged(PERMISSION)
    advance(40_000)
    expect(due).toEqual([])
    advance(20_000)
    expect(due.length).toBe(1)
  })

  for (const waitingFor of ['sandbox request', 'worker request']) {
    test(`${waitingFor}: kind permission`, () => {
      const { watch, due, advance, begin } = setUp()
      begin()
      watch.stateChanged({ status: 'waiting', waitingFor })
      advance(WAIT)
      expect(due[0].kind).toBe('permission')
    })
  }

  for (const waitingFor of ['input needed', 'goal proposal']) {
    test(`${waitingFor}: kind question`, () => {
      const { watch, due, advance, begin } = setUp()
      begin()
      watch.stateChanged({ status: 'waiting', waitingFor })
      advance(WAIT)
      expect(due[0].kind).toBe('question')
    })
  }

  test('dialog opened by the user: none', () => {
    const { watch, due, advance } = setUp()
    watch.stateChanged({ status: 'waiting', waitingFor: 'dialog open' })
    advance(120_000)
    expect(due).toEqual([])
  })

  test('disposed: none, and the watch goes on with the next prompt', () => {
    const { watch, due, advance, turn, begin } = setUp()
    begin()
    watch.stateChanged(PERMISSION)
    watch.dispose()
    advance(WAIT)
    expect(due).toEqual([])
    begin()
    turn()
    watch.stateChanged(IDLE)
    expect(due.length).toBe(1)
  })
})

describe('the tool that waits', () => {
  const waitWith = (calls: any[], ended: number[] = []) => {
    const { watch, due, advance, begin } = setUp()
    begin()
    const ends = calls.map(call => watch.toolCalled(call))
    ended.forEach(i => ends[i]())
    watch.stateChanged(PERMISSION)
    advance(WAIT)
    return due[0].tool
  }

  test('the only call under way is named', () => {
    const bash = { tool: 'Bash', description: 'Run the tests' }
    expect(waitWith([bash])).toEqual(bash)
  })

  test('a call that has ended is not named', () => {
    const edit = { tool: 'Edit' }
    expect(waitWith([{ tool: 'Bash', description: 'Run the tests' }, edit], [0])).toEqual(edit)
  })

  test('two calls under way: none is named, it could be either', () => {
    expect(waitWith([{ tool: 'Bash' }, { tool: 'Edit' }])).toBe(null)
  })

  test('the call that runs a subagent does not count', () => {
    const bash = { tool: 'Bash', description: 'Run the tests' }
    expect(waitWith([{ tool: 'Agent' }, bash])).toEqual(bash)
  })
})
