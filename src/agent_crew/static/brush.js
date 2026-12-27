// Small helpers that every scene paints with.

export const TURN = Math.PI * 2;

/** The same "random" numbers every time, so the picture does not jump when it is drawn again. */
function dice(seed) {
  return () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
}
export const many = (count, seed, make) => { const next = dice(seed); return Array.from({ length: count }, () => make(next)); };

export function fill(c, w, h, ...colours) {
  const paint = c.createLinearGradient(0, 0, 0, h);
  colours.forEach((colour, n) => paint.addColorStop(n / (colours.length - 1), colour));
  c.fillStyle = paint;
  c.fillRect(0, 0, w, h);
}
export function disc(c, x, y, r) { c.beginPath(); c.arc(x, y, Math.max(r, 0), 0, TURN); }

/** A closed shape from [x, y] points. */
export function shape(c, colour, ...points) {
  c.fillStyle = colour; c.beginPath();
  points.forEach(([x, y], n) => (n ? c.lineTo(x, y) : c.moveTo(x, y)));
  c.closePath(); c.fill();
}
export function dot(c, colour, x, y, r) { c.fillStyle = colour; disc(c, x, y, r); c.fill(); }
export function oval(c, colour, x, y, rx, ry, turn = 0) { c.fillStyle = colour; c.beginPath(); c.ellipse(x, y, rx, ry, turn, 0, TURN); c.fill(); }
/** Runs from 0 to 1 again and again. */
export const loop = (value) => ((value % 1) + 1) % 1;
