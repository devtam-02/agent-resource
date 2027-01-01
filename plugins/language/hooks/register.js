// What the person types in another language reaches Claude in English. Any failure passes the original on.
import { isTyped, ORIGINAL_NOTE, readOptions, translate } from './translate.js'

// What to pass on instead of `text` ({ text, original? }), or null to leave it as it is.
async function rewrite($, text, options) {
  const { enabled, rawPrefix } = readOptions(options)
  if (!enabled || !text) return null
  // White space must follow the prefix: `=======` and `=== Heading ===` are text.
  if (rawPrefix && text.startsWith(rawPrefix) && /^\s/.test(text.slice(rawPrefix.length))) {
    const rest = text.slice(rawPrefix.length).trimStart()
    return rest ? { text: rest } : null
  }
  const english = await translate($, text, options)
  return english === null ? null : { text: english, original: text }
}

// A built-in command reads its arguments as they are (a name, a path), so they are not rewritten.
// A command the list does not name, or no list at all, counts as not built in.
async function isBuiltIn($, command) {
  try {
    return (await $.command.list()).find(c => c.name === command)?.source === 'builtin'
  } catch {
    return false
  }
}

export function register(on, options) {
  on('prompt.submit', async ($, e, next) => {
    let passed = e
    try {
      // A command line: command.run has seen its arguments, and a rewrite of its text is not applied.
      const change = e.command || !isTyped(e) ? null : await rewrite($, e.text, options)
      if (change) {
        passed = { ...e, text: change.text }
        if (change.original !== undefined) passed.context = [...(e.context ?? []), ORIGINAL_NOTE + change.original]
      }
    } catch {
      passed = e
    }
    return next(passed)
  }).catch(($, e, next) => next(e))

  // command.run takes no context, so the original follows the English text in the arguments.
  on('command.run', async ($, e, next) => {
    let passed = e
    try {
      const change = isTyped(e) && !(await isBuiltIn($, e.command)) ? await rewrite($, e.args, options) : null
      if (change) {
        const { text, original } = change
        passed = { ...e, args: original === undefined ? text : `${text}\n\nOriginal prompt:\n${original}` }
      }
    } catch {
      passed = e
    }
    return next(passed)
  }).catch(($, e, next) => next(e))
}
