// Hides the products that do not match what is typed.
const find = document.querySelector('#find')
find.addEventListener('input', () => {
  const word = find.value.trim().toLowerCase()
  for (const item of document.querySelectorAll('.products li')) item.hidden = !item.textContent.toLowerCase().includes(word)
})
