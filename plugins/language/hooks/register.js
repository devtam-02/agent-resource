export function register(on, options) {
  on('prompt.submit', ($, e, next) => {
    $.ui.log('language: prompt.submit')
    return next(e)
  })

  on('command.run', ($, e, next) => {
    $.ui.log('language: command.run')
    return next(e)
  })
}
