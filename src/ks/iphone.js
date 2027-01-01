Object.defineProperty(Navigator.prototype, 'maxTouchPoints', { get: () => 5 })
Object.defineProperty(Navigator.prototype, 'standalone', { get: () => homeScreen })
const realMatchMedia = window.matchMedia.bind(window)
window.matchMedia = query => realMatchMedia(
  homeScreen ? query.replace(/\(\s*display-mode\s*:\s*standalone\s*\)/g, '(min-width: 0px)') : query)

const view = window.visualViewport
const state = { open: false, panned: 0 }
Object.defineProperty(view, 'height', { get: () => state.open ? phone.height_with_keyboard : innerHeight })
Object.defineProperty(view, 'offsetTop', { get: () => state.panned })
const noKeyboard = ['button', 'checkbox', 'color', 'file', 'hidden', 'image', 'radio', 'range', 'reset', 'submit']
const pickers = ['date', 'datetime-local', 'month', 'time', 'week']
const isPicker = el => el instanceof HTMLSelectElement || (el instanceof HTMLInputElement && pickers.includes(el.type))
const opensKeyboard = el => !isPicker(el) && !el?.readOnly && !el?.disabled && el?.inputMode !== 'none'
  && (el instanceof HTMLTextAreaElement || el?.isContentEditable || (el instanceof HTMLInputElement && !noKeyboard.includes(el.type)))
const hiddenByKeyboard = () => innerHeight - phone.height_with_keyboard
const announce = () => ['resize', 'scroll'].forEach(name => view.dispatchEvent(new Event(name)))
let touchedAt = -Infinity
for (const name of ['touchend', 'mousedown']) window.addEventListener(name, () => { touchedAt = performance.now() }, true)
const followFocus = () => {
  const el = document.activeElement
  const allowed = state.open || performance.now() - touchedAt < 1000
  const open = opensKeyboard(el) && allowed
  if (!open && !state.open) return
  state.open = open
  state.panned = open
    ? Math.min(Math.max(0, el.getBoundingClientRect().bottom + 12 - phone.height_with_keyboard), hiddenByKeyboard())
    : 0
  announce()
}
const zooms = () => !/maximum-scale\s*=\s*1(\.0*)?\s*(,|$)/.test(document.querySelector('meta[name="viewport"]')?.content ?? '')
window.addEventListener('focusin', event => {
  followFocus()
  const el = event.target, size = parseFloat(getComputedStyle(el).fontSize)
  if (state.open && opensKeyboard(el) && size < 16 && zooms())
    window.__iphoneProblem(`"${el.ariaLabel || el.placeholder || el.name || el.id || el.tagName.toLowerCase()}" has ${size}px text, so the iPhone zooms in when you tap it. use 16px`)
}, true)
window.addEventListener('focusout', () => setTimeout(followFocus, 0), true)
const fieldRemoved = new MutationObserver(() => { if (state.open && !opensKeyboard(document.activeElement)) followFocus() })
const watchDocument = () => fieldRemoved.observe(document, { subtree: true, childList: true })
watchDocument()

const staysHere = target => !target || /^_(self|parent|top)$/i.test(target)
const realOpen = window.open.bind(window)
window.open = (...details) => {
  if (!staysHere(details[1] ?? '_blank')) window.__iphoneNewTab()
  return realOpen(...details)
}
window.addEventListener('click', event => {
  const link = event.target.closest?.('a[href]')
  if (link && !event.defaultPrevented && !staysHere(link.target) && /^(https?|file):$/.test(link.protocol)) window.__iphoneNewTab()
})

const middleOf = el => { const box = el.getBoundingClientRect(); return (box.top + box.bottom) / 2 }
const scrollersOf = (el, edge) => {
  const scrollers = []
  for (let at = el; at; at = at.parentElement) {
    const style = getComputedStyle(at)
    if (at !== el && at !== document.scrollingElement && /auto|scroll/.test(style.overflowY)) scrollers.push(at)
    if (style.position === 'fixed' || (style.position === 'sticky' && style[edge] !== 'auto')) return { scrollers, pinned: true }
  }
  return { scrollers: [...scrollers, document.scrollingElement], pinned: false }
}
const stuckUnder = (el, edge, distance) => {
  const room = scrollersOf(el, edge).scrollers.reduce((sum, at) =>
    sum + (edge === 'top' ? at.scrollTop : at.scrollHeight - at.clientHeight - at.scrollTop), 0)
  return room < distance
}

const tappable = 'button, a[href], input:not([type=hidden]), textarea, select, summary, [role=button], [role=link], [role=tab], [role=menuitem], [role=option], [role=switch], [contenteditable=true]'
const nameOf = el => (el.ariaLabel || el.innerText || el.placeholder || el.title || el.value || '').trim().replace(/\s+/g, ' ').slice(0, 60)
const shown = () => [...document.querySelectorAll(tappable)].filter(el => {
  const box = el.getBoundingClientRect()
  return box.width && box.height && box.bottom > 0 && box.top < innerHeight && el.checkVisibility({ visibilityProperty: true })
})
const visible = el => {
  const box = el.getBoundingClientRect()
  return box.width > 0 && box.height > 0 && el.checkVisibility({ visibilityProperty: true })
}
const wholeWords = (text, flags) => new RegExp(`(?<![\\p{L}\\p{M}\\p{N}_])${text.replace(/[\\^$.*+?()[\]{}|/]/g, '\\$&')}(?![\\p{L}\\p{M}\\p{N}_])`, flags)
window.__iphone = {
  watchDocument,
  visible: found => found.flatMap((el, at) => visible(el) ? [at] : []),
  say: (found, text) => {
    const words = text.trim().replace(/\s+/g, ' ')
    const asWritten = wholeWords(words, 'u'), anyCase = wholeWords(words, 'iu')
    return found.some(el => {
      const shown = [el.innerText ?? el.textContent, el.value].map(said => String(said ?? '').replace(/\s+/g, ' '))
      const styled = () => [el, ...el.querySelectorAll('*')].some(part => getComputedStyle(part).textTransform !== 'none')
      return visible(el) && (shown.some(said => asWritten.test(said)) || (shown.some(said => anyCase.test(said)) && styled()))
    })
  },
  use: size => { phone = size },
  still: ([quiet, limit]) => new Promise(done => {
    const finish = () => { watcher.disconnect(); clearTimeout(timer); clearTimeout(stop); done() }
    let timer = setTimeout(finish, quiet)
    const stop = setTimeout(finish, limit)
    const watcher = new MutationObserver(() => { clearTimeout(timer); timer = setTimeout(finish, quiet) })
    watcher.observe(document, { subtree: true, childList: true, characterData: true })
  }),
  scroll: by => {
    for (let el = document.elementFromPoint(innerWidth / 2, innerHeight / 2); el; el = el.parentElement) {
      const before = el.scrollTop, scrolls = el === document.scrollingElement || /auto|scroll/.test(getComputedStyle(el).overflowY)
      if (scrolls) el.scrollBy({ top: by, behavior: 'instant' })
      if (el.scrollTop !== before) return true
    }
    return false
  },
  names: () => [...new Set(shown().map(nameOf).filter(Boolean))],
  input: () => isPicker(document.activeElement) ? 'picker' : state.open ? 'keyboard' : 'none',
  behindKeyboard: el => {
    if (!state.open) return false
    const offBy = () => {
      const middle = middleOf(el), bottom = state.panned + phone.height_with_keyboard
      return middle > bottom ? middle - bottom + 20 : middle < state.panned ? middle - state.panned - 20 : 0
    }
    const { scrollers, pinned } = scrollersOf(el, 'bottom')
    for (const at of scrollers) if (offBy()) at.scrollBy({ top: offBy(), behavior: 'instant' })
    if (offBy() && !pinned) {
      state.panned = Math.min(Math.max(0, state.panned + offBy()), hiddenByKeyboard())
      announce()
    }
    return offBy() !== 0
  },
  underNotch: () => shown().filter(el => {
    const middle = middleOf(el), bar = innerHeight - phone.bottom_inset
    return (middle < phone.top_inset && stuckUnder(el, 'top', phone.top_inset - middle))
      || (middle > bar && stuckUnder(el, 'bottom', middle - bar))
  }).map(el => nameOf(el) || el.tagName.toLowerCase()),
}
