// Open a page, wait (up to 8 s) for the part to be drawn, scroll to it and flash it.
export function jump(href: string, sel: string) {
  location.hash = href
  let tries = 0
  const look = () => {
    const el = document.querySelector<HTMLElement>(sel)
    if (!el) { if (++tries < 40 && location.hash === href) setTimeout(look, 200); return }
    el.scrollIntoView({ block: 'center' })
    el.classList.add('flash')
    setTimeout(() => el.classList.remove('flash'), 3000)
  }
  setTimeout(look, 200)  // after the page's own scroll to the top
}
