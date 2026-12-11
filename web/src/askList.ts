/** "Colour, Delivery date" -> ["colour", "delivery_date"]: the names the API accepts (a-z, 0-9 and _, starting with a letter, at most 30 characters), at most 5, no repeats. */
export const askList = (s: string): string[] => [...new Set(
  s.split(/[,\n]/)
    .map(x => x.trim().toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^[^a-z]+/, '').replace(/_+$/, '').slice(0, 30).replace(/_+$/, ''))
    .filter(Boolean),
)].slice(0, 5)
