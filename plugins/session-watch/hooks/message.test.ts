import { describe, expect, test } from 'claude-code/testing'
import { buildText, details, isSafe } from './message.js'

const OPTIONS = { model: 'haiku', language: 'English' }
const done = (more = {}) => ({
  kind: 'done', prompt: 'write the plan', earlier: [], activity: [], tool: null, stillRunning: false, ...more,
})
const permission = (tool: any) => done({ kind: 'permission', tool })
const question = (tool: any) => done({ kind: 'question', tool })
const DETAILS = { work: 'The export page.', request: 'Allow the tests to run.', purpose: 'Check the fix.' }

describe('the text of a message', () => {
  const cases: [any, any, string[]][] = [
    [DETAILS, { kind: 'permission' }, [
      'demo', 'Working on: The export page.', 'Request: Allow the tests to run.', 'Purpose: Check the fix.',
      'Status: waiting for a permission',
    ]],
    [{ work: 'The export page.' }, { kind: 'done' }, ['demo', 'Working on: The export page.', 'Status: done']],
    [{}, { kind: 'done', stillRunning: true }, ['demo', 'Status: done, a subagent is still running']],
    [{}, { kind: 'question' }, ['demo', 'Status: waiting for an answer']],
    [{}, { kind: 'error' }, ['demo', 'Status: stopped on an error']],
  ]
  for (const [known, event, lines] of cases) {
    test(lines.join(' / '), () => expect(buildText({ folder: 'demo', details: known, event })).toBe(lines.join('\n')))
  }
})

describe('the filter', () => {
  // Token-like values are built from parts, so that a secret scanner does not stop on this file.
  const bad: Record<string, string> = {
    'an sk- key': 'key ' + 'sk-' + 'abc123def456',
    'a GitHub token': 'used ' + 'ghp_' + 'abc123',
    'an AWS key': 'used ' + 'AKIA' + 'ABCDEFGH12345678',
    'a Slack token': 'used ' + 'xox' + 'b-' + '12345-abcde',
    'a GitLab token': 'used ' + 'glpat' + '-' + 'abc123',
    'a Google key': 'used ' + 'AIza' + 'SyAbc123',
    'a new GitHub token': 'used ' + 'github_' + 'pat_' + 'abc123',
    'a quoted key': 'It sets {"password": "abc"} there.',
    'a password in words': 'The password is hunter2.',
    'a Telegram bot token': 'used ' + '123456789' + ':' + 'AAabcdefghijklmnopqrstuvwxyz_-12345',
    'a JWT': 'used ' + 'eyJhbGci' + '.' + 'eyJzdWIi' + '.' + 'c2ln',
    'a URL': 'see https://example.com/x',
    'an IPv4 address': 'on 10.0.0.1',
    'an e-mail address': 'mail a@example.com',
    'a token with a value': 'token: abc',
    'a password with a value': 'The Password = abc',
    'an API key with a value': 'api_key=abc',
    'a secret with a value': 'secret : abc',
    'a password without a sign': 'Log in with password hunter2.',
    'a password of digits': 'Log in with the password 123456.',
    'a short word for a password': 'Use pwd: abc',
    'a passphrase': 'The passphrase is abc.',
    'a Vietnamese password without marks': 'mat khau: abc',
    'code': 'run `rm x`',
    'more than 200 characters': 'a b '.repeat(50) + 'a',
    'a line break': 'one\ntwo',
    '32 letters and digits in one run': 'id ' + 'a1'.repeat(16),
  }
  for (const [name, text] of Object.entries(bad)) {
    test(`refuses ${name}`, () => expect(isSafe(text)).toBe(false))
  }

  test('lets a plain sentence through', () => {
    expect(isSafe('The plan is written and the tokens are counted.')).toBe(true)
    expect(isSafe('x '.repeat(100))).toBe(true)
    expect(isSafe('Show the token count per prompt and add a password reset page.')).toBe(true)
    expect(isSafe('Keep a token for 5 minutes.')).toBe(true)
  })

  test('lets a Vietnamese sentence through', () => {
    expect(isSafe('Đã viết xong kế hoạch.')).toBe(true)
  })

  test('refuses a Vietnamese word for a password with a value', () => {
    expect(isSafe('Mật khẩu: abc')).toBe(false)
    expect(isSafe('Mật khẩu là abc')).toBe(false)
  })
})

describe('the details', () => {
  // `details` is called by itself here, so its engine is a plain object that keeps what it was asked.
  const engine = (reply: any, redact = async (text: string) => text) => {
    const requests: any[] = []
    const logged: string[] = []
    const $ = {
      model: {
        complete: async (request: any) => {
          requests.push(request)
          if (reply instanceof Error) throw reply
          return reply
        },
      },
      session: { redact },
      ui: { log: (text: string) => { logged.push(text) } },
    }
    return { $, requests, logged }
  }
  const says = (text: string) => ({ isAnswered: true, text })
  const answers = (known: any) => says(JSON.stringify(known))

  test('are what the model answers', async () => {
    const { $, requests } = engine(answers(DETAILS))
    expect(await details($, done(), OPTIONS)).toEqual(DETAILS)
    expect(requests[0]).toMatchObject({ model: 'haiku', timeoutMs: 15000 })
    expect(requests[0].system).toContain('English')
    expect(requests[0].prompt).toContain('write the plan')
  })

  test('are read from an answer in a code block', async () => {
    const { $ } = engine(says('```json\n' + JSON.stringify(DETAILS) + '\n```'))
    expect(await details($, done(), OPTIONS)).toEqual(DETAILS)
  })

  test('the prompts before and the work under way are given too', async () => {
    const { $, requests } = engine(answers(DETAILS))
    await details($, done({ prompt: 'go on', earlier: ['fix the export'], activity: ['Run the tests'] }), OPTIONS)
    expect(requests[0].prompt).toContain('fix the export')
    expect(requests[0].prompt).toContain('Run the tests')
  })

  test('long texts are cut: the prompt to 4000 characters, the others to 1000', async () => {
    const { $, requests } = engine(answers(DETAILS))
    const long = (letter: string) => letter.repeat(5000)
    await details($, done({ prompt: long('p'), earlier: [long('q')], activity: [long('r')] }), OPTIONS)
    const longestRun = (letter: string) =>
      Math.max(...requests[0].prompt.match(new RegExp(`${letter}+`, 'g')).map((run: string) => run.length))
    expect(['p', 'q', 'r'].map(longestRun)).toEqual([4000, 1000, 1000])
  })

  test('a permission: the work, the tool, its description and file, never the command', async () => {
    const { $, requests } = engine(answers(DETAILS))
    const tool = { tool: 'Bash', description: 'Run the tests', file: 'plan.md', command: 'pytest --secret-flag' }
    await details($, permission(tool), OPTIONS)
    const sent = JSON.stringify(requests[0])
    for (const text of ['write the plan', 'Bash', 'Run the tests', 'plan.md']) expect(sent).toContain(text)
    expect(sent).not.toContain('secret-flag')
  })

  test('a question: its text', async () => {
    const { $, requests } = engine(answers(DETAILS))
    await details($, question({ tool: 'AskUserQuestion', question: 'Which colour?' }), OPTIONS)
    expect(requests[0].prompt).toContain('Which colour?')
  })

  test('which tool asks is not known: the work is still told, a request is not made up', async () => {
    const { $ } = engine(answers(DETAILS))
    expect(await details($, permission(null), OPTIONS)).toEqual({ work: DETAILS.work, purpose: DETAILS.purpose })
  })

  test('nothing is known at all: no model call', async () => {
    const { $, requests } = engine(answers(DETAILS))
    expect(await details($, { ...permission(null), prompt: '' }, OPTIONS)).toEqual({})
    expect(requests).toEqual([])
  })

  test('one unsafe part is left out, the others stay, and the log does not hold it', async () => {
    const { $, logged } = engine(answers({ ...DETAILS, request: 'See https://example.com/private-page' }))
    expect(await details($, done(), OPTIONS)).toEqual({ work: DETAILS.work, purpose: DETAILS.purpose })
    expect(logged.length).toBe(1)
    expect(logged[0]).not.toContain('private-page')
  })

  test('a part that is empty or not a text is left out', async () => {
    const { $ } = engine(answers({ work: ' The export page. ', request: '', purpose: 7, other: 'x' }))
    expect(await details($, done(), OPTIONS)).toEqual({ work: 'The export page.' })
  })

  const redactions: Record<string, any> = {
    'the engine finds a credential': async () => 'Used [REDACTED].',
    'the engine cannot check it': async () => { throw new Error('refused') },
  }
  for (const [name, redact] of Object.entries(redactions)) {
    test(`${name}: left out`, async () => {
      const { $, logged } = engine(answers({ work: 'Used private-value.' }), redact)
      expect(await details($, done(), OPTIONS)).toEqual({})
      expect(logged.length).toBe(1)
      expect(logged[0]).not.toContain('private-value')
    })
  }

  const failures: Record<string, any> = {
    'a refused call': new Error('refused'),
    'no answer': { isAnswered: false, reason: 'timeout' },
    'an empty answer': says('  '),
    'an answer that is not JSON': says('The private-page is ready.'),
    'an answer that was cut off': says('{"work": "The private-page'),
    'an answer that is null': says('null'),
  }
  for (const [name, reply] of Object.entries(failures)) {
    test(`${name}: nothing, and the log does not hold the text`, async () => {
      const { $, logged } = engine(reply)
      expect(await details($, done(), OPTIONS)).toEqual({})
      expect(logged.length).toBe(1)
      expect(logged[0]).not.toContain('private-page')
    })
  }
})
