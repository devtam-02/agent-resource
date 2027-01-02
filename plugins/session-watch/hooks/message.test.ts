import { describe, expect, test } from 'claude-code/testing'
import { buildText, isSafe, sentence } from './message.js'

const OPTIONS = { model: 'haiku', language: 'English' }
const done = (more = {}) => ({
  kind: 'done', prompt: 'write the plan', answer: 'I wrote it in four parts.', tool: null, stillRunning: false, ...more,
})
const permission = (tool: any) => done({ kind: 'permission', answer: '', tool })
const question = (tool: any) => done({ kind: 'question', answer: '', tool })

describe('the text of a message', () => {
  const cases: [string | null, any, string][] = [
    ['The plan is written.', { kind: 'done', stillRunning: false }, 'demo: The plan is written. Status: done'],
    [null, { kind: 'done', stillRunning: false }, 'demo. Status: done'],
    [null, { kind: 'done', stillRunning: true }, 'demo. Status: done, a subagent is still running'],
    [null, { kind: 'permission' }, 'demo. Status: waiting for a permission'],
    [null, { kind: 'question' }, 'demo. Status: waiting for an answer'],
    [null, { kind: 'error' }, 'demo. Status: stopped on an error'],
  ]
  for (const [words, event, text] of cases) {
    test(text, () => expect(buildText({ folder: 'demo', sentence: words, event })).toBe(text))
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
    'code': 'run `rm x`',
    'more than 200 characters': 'a b '.repeat(50) + 'a',
    'a line break': 'one\ntwo',
    '32 letters and digits in one run': 'id ' + 'a1'.repeat(16),
  }
  for (const [name, text] of Object.entries(bad)) {
    test(`refuses ${name}`, () => expect(isSafe(text, done())).toBe(false))
  }

  test('lets a plain sentence through', () => {
    expect(isSafe('The plan is written and the tokens are counted.', done())).toBe(true)
    expect(isSafe('x '.repeat(100), done())).toBe(true)
  })

  test('lets a Vietnamese sentence through', () => {
    expect(isSafe('Đã viết xong kế hoạch.', done())).toBe(true)
  })

  test('refuses a Vietnamese word for a password with a value', () => {
    expect(isSafe('Mật khẩu: abc', done())).toBe(false)
    expect(isSafe('Mật khẩu là abc', done())).toBe(false)
  })

  test('refuses a sentence copied from the prompt or the answer', () => {
    const copied = 'The customer wants a refund today.'
    expect(isSafe(copied, done({ prompt: `Read this. ${copied} Then answer.` }))).toBe(false)
    expect(isSafe(copied, done({ answer: 'the customer wants\na refund today' }))).toBe(false)
  })

  test('lets a short sentence through that the answer holds too', () => {
    expect(isSafe('Tests pass.', done({ answer: 'Tests pass.' }))).toBe(true)
  })
})

describe('the sentence', () => {
  // `sentence` is called by itself here, so its engine is a plain object that keeps what it was asked.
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

  test('is what the model answers', async () => {
    const { $, requests } = engine(says(' The plan is written.\n'))
    expect(await sentence($, done(), OPTIONS)).toBe('The plan is written.')
    expect(requests[0]).toMatchObject({ model: 'haiku', maxTokens: 200, timeoutMs: 15000 })
    expect(requests[0].system).toContain('English')
    expect(requests[0].prompt).toContain('write the plan')
    expect(requests[0].prompt).toContain('I wrote it in four parts.')
  })

  test('the prompt and the answer are cut to 4000 characters each', async () => {
    const { $, requests } = engine(says('Fine.'))
    await sentence($, done({ prompt: 'p'.repeat(5000), answer: 'q'.repeat(5000) }), OPTIONS)
    expect(requests[0].prompt).toContain('p'.repeat(4000))
    expect(requests[0].prompt).not.toContain('p'.repeat(4001))
    expect(requests[0].prompt).not.toContain('q'.repeat(4001))
  })

  test('a permission: the tool and its description, never the command', async () => {
    const { $, requests } = engine(says('Claude wants to run the tests.'))
    const tool = { tool: 'Bash', description: 'Run the tests', command: 'pytest --secret-flag' }
    await sentence($, permission(tool), OPTIONS)
    const sent = JSON.stringify(requests[0])
    expect(sent).toContain('Run the tests')
    expect(sent).not.toContain('secret-flag')
    expect(sent).not.toContain('write the plan')
  })

  test('a question: its text', async () => {
    const { $, requests } = engine(says('Claude asks for the colour.'))
    await sentence($, question({ tool: 'AskUserQuestion', question: 'Which colour?' }), OPTIONS)
    expect(requests[0].prompt).toContain('Which colour?')
  })

  test('nothing is known of what waits: no model call', async () => {
    const { $, requests } = engine(says('Something.'))
    expect(await sentence($, permission(null), OPTIONS)).toBe(null)
    expect(await sentence($, question(null), OPTIONS)).toBe(null)
    expect(requests).toEqual([])
  })

  const redactions: Record<string, any> = {
    'the engine finds a credential': async () => 'Used [REDACTED].',
    'the engine cannot check it': async () => { throw new Error('refused') },
  }
  for (const [name, redact] of Object.entries(redactions)) {
    test(`${name}: null`, async () => {
      const { $, logged } = engine(says('Used private-value.'), redact)
      expect(await sentence($, done(), OPTIONS)).toBe(null)
      expect(logged.length).toBe(1)
      expect(logged[0]).not.toContain('private-value')
    })
  }

  const failures: Record<string, any> = {
    'a refused call': new Error('refused'),
    'no answer': { isAnswered: false, reason: 'timeout' },
    'an empty answer': says('  '),
    'an unsafe answer': says('See https://example.com/private-page'),
  }
  for (const [name, reply] of Object.entries(failures)) {
    test(`${name}: null, and the log does not hold the text`, async () => {
      const { $, logged } = engine(reply)
      expect(await sentence($, done(), OPTIONS)).toBe(null)
      expect(logged.length).toBe(1)
      expect(logged[0]).not.toContain('private-page')
    })
  }
})
