// Puts the words of info.xml on the page. An empty entry leaves its place out.
fetch('info.xml').then(r => r.text()).then(text => {
  const xml = new DOMParser().parseFromString(text, 'application/xml')
  if (xml.querySelector('parsererror')) throw new Error('info.xml has a mistake in it')
  const say = tag => (xml.querySelector('info > ' + tag)?.textContent ?? '').trim()
  for (const el of document.querySelectorAll('[data-from]')) {
    const words = say(el.dataset.from)
    el.textContent = words
    el.hidden = !words
  }
  document.title = say('name') || document.title

  const rows = [...xml.querySelectorAll('hours > day')].map(day => {
    const tr = document.createElement('tr'), th = document.createElement('th'), td = document.createElement('td')
    th.scope = 'row'
    th.textContent = day.getAttribute('name')
    td.textContent = day.textContent.trim()
    tr.append(th, td)
    return tr
  })
  document.querySelector('#hours tbody').append(...rows)
  document.querySelector('#hours').hidden = !rows.length

  const at = document.querySelector('#contact address'), phone = say('phone')
  at.append(say('address'))
  if (phone) {
    const a = document.createElement('a')
    a.href = 'tel:' + phone.replace(/[^+\d]/g, '')
    a.textContent = phone
    at.append(document.createElement('br'), a)
  }
  document.querySelector('#contact').hidden = !say('address') && !phone
}).catch(e => console.error(e))
