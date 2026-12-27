// The storybook themes: wizard school, cat and bird, pink detective, comic book and arcade. All characters are our own.

import { TURN, disc, dot, fill, loop, many, oval, shape } from "./brush.js";

const candles = many(24, 31, (r) => ({ x: r(), y: 0.04 + r() * 0.5, a: r() * TURN, tall: 9 + r() * 9 }));
const sparks = many(60, 13, (r) => ({ x: r(), y: r(), size: 0.5 + r() * 1.3, a: r() * TURN }));
const clouds = many(6, 19, (r) => ({ x: r(), y: 0.05 + r() * 0.35, size: 20 + r() * 22, speed: 0.004 + r() * 0.006 }));
const blocks = many(26, 29, (r) => ({ wide: 0.6 + r() * 0.8, tall: 0.1 + r() * 0.2, lit: r() }));

/* Wizard school */

function tower(c, x, base, wide, tall, time, n) {
  shape(c, "#120a14", [x - wide / 2, base], [x - wide / 2, base - tall], [x + wide / 2, base - tall], [x + wide / 2, base]);
  shape(c, "#120a14", [x - wide * 0.72, base - tall], [x, base - tall - wide * 1.5], [x + wide * 0.72, base - tall]);
  for (let row = 0; row < 3; row += 1) {
    c.fillStyle = `rgba(255, 206, 110, ${0.55 + 0.3 * Math.sin(time * 1.3 + n * 3 + row * 2)})`;
    c.fillRect(x - wide * 0.1, base - tall + wide * (0.3 + row * 0.6), wide * 0.2, wide * 0.3);
  }
}

function candle(c, x, y, tall, time, a) {
  const flame = 0.75 + 0.25 * Math.sin(time * 9 + a * 5);
  dot(c, `rgba(255, 200, 100, ${0.13 * flame})`, x, y - 5, 17);
  c.fillStyle = "#f1e4c8"; c.fillRect(x - 1.8, y, 3.6, tall);
  oval(c, "#ffc65c", x, y - 4.5, 2.2, 4.6 * flame);
}

function hat(c, x, y, s, time) {
  oval(c, "#4b2a6b", x, y, 20 * s, 5 * s);
  shape(c, "#5f3688", [x - 12 * s, y - 1], [x - 4 * s, y - 25 * s], [x + (9 + Math.sin(time) * 1.5) * s, y - 33 * s], [x + 5 * s, y - 20 * s], [x + 12 * s, y - 1]);
  shape(c, "#e8b84f", [x - 11.6 * s, y - 2 * s], [x - 9.8 * s, y - 7 * s], [x + 10.4 * s, y - 7 * s], [x + 11.8 * s, y - 2 * s]);
}

function wizard(c, w, h, time) {
  fill(c, w, h, "#1d1230", "#341a34", "#3b1c26");
  for (const s of sparks) dot(c, `rgba(255, 232, 190, ${0.2 + 0.5 * Math.abs(Math.sin(time * 0.6 + s.a))})`, s.x * w, s.y * h * 0.8, s.size);
  const size = Math.min(w, h);
  dot(c, "rgba(255, 230, 180, .1)", w * 0.84, h * 0.17, size * 0.13); dot(c, "#f7e3b5", w * 0.84, h * 0.17, size * 0.06);
  shape(c, "#23121f", [0, h], [0, h * 0.86], [w * 0.2, h * 0.78], [w * 0.5, h * 0.84], [w * 0.8, h * 0.76], [w, h * 0.85], [w, h]);
  [[0.05, 0.05, 0.2], [0.11, 0.07, 0.3], [0.18, 0.05, 0.17], [0.82, 0.05, 0.2], [0.89, 0.075, 0.33], [0.96, 0.05, 0.22]].forEach(([x, wide, tall], n) => tower(c, x * w, h * 0.96, wide * size, tall * h, time, n));
  shape(c, "#120a14", [0, h], [0, h * 0.94], [w * 0.24, h * 0.93], [w * 0.5, h * 0.965], [w * 0.77, h * 0.92], [w, h * 0.94], [w, h]);
  for (const one of candles) candle(c, one.x * w, one.y * h + Math.sin(time * 0.7 + one.a) * 7, one.tall, time, one.a);
}

function cauldron(c, w, h, time) {
  fill(c, w, h, "#241536", "#3b1c2c");
  for (const [n, x] of [0.08, 0.24, 0.8, 0.93].entries()) candle(c, x * w, h * 0.2 + Math.sin(time + n * 2) * 3, 9, time, n);
  hat(c, w * 0.3, h * 0.8, 1.2, time);
  const x = w * 0.64, y = h * 0.66;
  for (let n = 0; n < 7; n += 1) {
    const up = loop(time * 0.28 + n / 7);
    dot(c, `rgba(126, 232, 160, ${0.75 * (1 - up)})`, x + Math.sin(time * 1.4 + n * 2.3) * 9, y - 10 - up * 34, 2 + up * 4.5);
  }
  oval(c, "#17101c", x, y + 4, 21, 15); oval(c, "#2c2233", x, y - 7, 19, 5); oval(c, "#7ee8a0", x, y - 7, 15, 3.3);
  shape(c, "#ff9a45", [x - 11, y + 24], [x - 5, y + 15 + Math.sin(time * 11) * 2], [x, y + 21], [x + 5, y + 14 + Math.cos(time * 12) * 2], [x + 11, y + 24]);
}

/* Cat and bird: a striped ginger cat that never catches the blue bird */

function cat(c, x, y, s, time) {
  c.save(); c.translate(x, y - Math.abs(Math.sin(time * 7)) * 3 * s); c.scale(s, s);
  c.strokeStyle = "#d9772b"; c.lineCap = "round"; c.lineWidth = 5;
  c.beginPath(); c.moveTo(-18, -2); c.quadraticCurveTo(-33, -8, -30 + Math.sin(time * 5) * 4, -24); c.stroke();
  for (const [from, phase] of [[-13, 0], [-7, 2], [9, 3.2], [14, 5]]) { c.beginPath(); c.moveTo(from, 5); c.lineTo(from + Math.sin(time * 14 + phase) * 7, 16); c.stroke(); }
  oval(c, "#ea8a38", 0, 0, 21, 10);
  c.strokeStyle = "#b85c1a"; c.lineWidth = 2.4;
  for (const n of [-10, -3, 4]) { c.beginPath(); c.moveTo(n, -8.6); c.lineTo(n - 1.5, -2); c.stroke(); }
  shape(c, "#ea8a38", [11, -14], [12, -27], [20, -19]); shape(c, "#ea8a38", [22, -19], [31, -26], [31, -13]);
  dot(c, "#ea8a38", 21, -11, 11.5); oval(c, "#ffe6c7", 26, -7, 6, 4.4);
  dot(c, "#fff", 18.5, -14, 3.2); dot(c, "#fff", 26, -14, 3.2); dot(c, "#20140c", 19.8, -14, 1.6); dot(c, "#20140c", 27.3, -14, 1.6);
  dot(c, "#7a3b1c", 28.5, -8.6, 1.7);
  c.restore();
}

function bird(c, x, y, s, time) {
  c.save(); c.translate(x, y); c.scale(s, s);
  shape(c, "#2f6fc4", [-8, 0], [-19, -5], [-18, 4]);
  oval(c, "#4a95ea", 0, 0, 10.5, 8.5); oval(c, "#dcefff", 2.5, 3, 6, 4.4);
  oval(c, "#2f6fc4", -2, -4 + Math.sin(time * 18) * 3, 7.5, 3.4, Math.sin(time * 18) * 0.7);
  shape(c, "#f3a21d", [9, -3], [17, -0.5], [9, 2]); dot(c, "#fff", 5.5, -3, 2.7); dot(c, "#10233c", 6.4, -3, 1.4);
  c.restore();
}

function fence(c, w, base, tall, colour) {
  c.fillStyle = colour;
  c.fillRect(0, base - tall * 0.72, w, tall * 0.13); c.fillRect(0, base - tall * 0.3, w, tall * 0.13);
  for (let x = tall * 0.2; x < w; x += tall * 0.55) shape(c, colour, [x, base], [x, base - tall * 0.85], [x + tall * 0.13, base - tall], [x + tall * 0.26, base - tall * 0.85], [x + tall * 0.26, base]);
}

function garden(c, w, h, time) {
  fill(c, w, h, "#d5edfb", "#eef8fb", "#fdf3d9");
  dot(c, "rgba(255, 214, 92, .3)", w * 0.92, h * 0.12, 62); dot(c, "#ffd65c", w * 0.92, h * 0.12, 33);
  for (const one of clouds) {
    const x = loop(one.x + time * one.speed) * (w + 200) - 100, y = one.y * h;
    for (const [dx, dy, r] of [[0, 0, 1], [0.9, 0.15, 0.75], [-0.9, 0.2, 0.7]]) dot(c, "rgba(255, 255, 255, .85)", x + dx * one.size, y + dy * one.size, r * one.size);
  }
  oval(c, "#d3ebb9", w * 0.2, h * 1.02, w * 0.45, h * 0.24); oval(c, "#c5e3a7", w * 0.8, h * 1.04, w * 0.5, h * 0.23);
  fence(c, w, h * 0.95, h * 0.13, "#fbfdf8");
  c.fillStyle = "#a9d186"; c.fillRect(0, h * 0.94, w, h);
  const run = loop(time * 0.055) * (w + 420) - 210;
  bird(c, run + 105, h * 0.86 + Math.sin(time * 4) * 9, 1.25, time); cat(c, run, h * 0.955, 1.25, time);
}

function chaseSmall(c, w, h, time) {
  fill(c, w, h, "#cbe8fa", "#fdf3d9");
  dot(c, "#ffd65c", w * 0.9, h * 0.2, 8);
  c.save(); c.translate(-loop(time * 0.35) * h * 0.605, 0); fence(c, w + h, h * 0.86, h * 1.1, "rgba(255, 255, 255, .85)"); c.restore();
  c.fillStyle = "#9ccb78"; c.fillRect(0, h * 0.82, w, h);
  cat(c, w * 0.34 + Math.sin(time * 0.9) * 9, h * 0.72, 0.95, time); bird(c, w * 0.72 + Math.sin(time * 0.9 + 0.6) * 9, h * 0.42 + Math.sin(time * 4) * 5, 0.95, time);
}

/* Pink detective: a flamingo in a hat follows the tracks */

function lens(c, x, y, r, glass) {
  c.strokeStyle = "#7d2450"; c.lineCap = "round"; c.lineWidth = r * 0.26;
  c.beginPath(); c.moveTo(x + r * 0.75, y + r * 0.75); c.lineTo(x + r * 1.6, y + r * 1.6); c.stroke();
  c.fillStyle = glass; disc(c, x, y, r); c.fill(); c.lineWidth = r * 0.16; c.stroke();
}

function flamingo(c, x, y, s, time) {
  c.save(); c.translate(x, y); c.scale(s, s);
  const step = Math.sin(time * 3.2) * 7;
  c.strokeStyle = "#c93a78"; c.lineCap = "round"; c.lineWidth = 2.6;
  for (const way of [1, -1]) { c.beginPath(); c.moveTo(way * 2, 6); c.lineTo(way * step * 0.5, 17); c.lineTo(way * step, 28); c.lineTo(way * step + 5, 28); c.stroke(); }
  oval(c, "#f3609c", 0, 0, 15, 9.5, -0.15); shape(c, "#dd4585", [-10, -6], [-24, -3], [-11, 5]);
  c.strokeStyle = "#f3609c"; c.lineWidth = 5.6; c.beginPath(); c.moveTo(11, -3); c.bezierCurveTo(25, -9, 5, -20, 16, -29); c.stroke();
  dot(c, "#f3609c", 17, -30, 6.3); shape(c, "#3a1028", [22, -32], [32, -25], [21, -26.5]);
  dot(c, "#fff", 18.5, -31, 2); dot(c, "#3a1028", 19.1, -31, 1.1);
  oval(c, "#6b4a35", 16, -35.5, 12, 2.7, -0.08); shape(c, "#7d5840", [9, -36], [10.5, -45], [21, -46], [23, -37]); shape(c, "#3a1028", [9, -36], [9.4, -38.6], [22.6, -39.6], [23, -37]);
  c.restore();
}

function skyline(c, w, h, base, colour) {
  let x = -10;
  for (const one of blocks) {
    const wide = one.wide * w * 0.05, tall = one.tall * h;
    c.fillStyle = colour; c.fillRect(x, base - tall, wide + 1, tall + h);
    c.fillStyle = "rgba(255, 250, 225, .75)";
    for (let y = base - tall + 9; y < base - 8; y += 16) if (loop(one.lit * 7 + y * 0.13) > 0.45) c.fillRect(x + wide * 0.25, y, 5, 7);
    x += wide;
  }
}

function pink(c, w, h, time) {
  fill(c, w, h, "#ffe3ee", "#ffd3e4", "#ffc3da");
  c.fillStyle = "rgba(255, 255, 255, .26)";
  for (let n = -1; n < 7; n += 1) { const x = n * w * 0.2 + loop(time * 0.01) * w * 0.2; c.beginPath(); c.moveTo(x, 0); c.lineTo(x + w * 0.08, 0); c.lineTo(x - w * 0.1, h); c.lineTo(x - w * 0.18, h); c.fill(); }
  skyline(c, w, h, h * 0.96, "#ffb1cf");
  dot(c, "rgba(255, 252, 220, .4)", w * (0.5 + 0.36 * Math.sin(time * 0.17)), h * (0.5 + 0.26 * Math.sin(time * 0.23)), Math.min(w, h) * 0.17);
  const walk = loop(time * 0.03) * 1.25;
  for (let n = 0; n < 34; n += 1) {
    const at = n / 34, age = walk - at;
    if (age > 0 && age < 0.45) oval(c, `rgba(176, 40, 104, ${0.38 * (1 - age / 0.45)})`, at * w, h * (0.905 + (n % 2) * 0.024), 7, 3.6);
  }
  flamingo(c, walk * w + 12, h * 0.875, 1.25, time);
  lens(c, w * 0.93, h * 0.12, 23, "rgba(255, 255, 255, .55)");
}

function pinkSmall(c, w, h, time) {
  fill(c, w, h, "#ffdbe9", "#ffbfd8"); skyline(c, w, h, h * 0.9, "#ffa5c8");
  c.fillStyle = "#e985ae"; c.fillRect(0, h * 0.89, w, h);
  flamingo(c, w * 0.36, h * 0.63 - Math.abs(Math.sin(time * 3.2)) * 1.4, 0.92, time);
  lens(c, w * 0.62 + Math.sin(time * 0.8) * 11, h * 0.5 + Math.cos(time * 0.8) * 5, 10.5, "rgba(255, 255, 255, .6)");
}

/* Comic book */

function burst(c, x, y, r, turn, colour) {
  c.beginPath();
  for (let n = 0; n < 22; n += 1) { const far = n % 2 ? r * 0.66 : r, a = turn + (n / 22) * TURN; c.lineTo(x + Math.cos(a) * far * 1.25, y + Math.sin(a) * far); }
  c.closePath(); c.fillStyle = colour; c.fill(); c.strokeStyle = "#1b1b22"; c.lineWidth = 2.4; c.stroke();
}

function shout(c, word, x, y, size, turn) {
  c.save(); c.translate(x, y); c.rotate(turn);
  c.font = `900 italic ${size}px Impact, "Arial Black", sans-serif`; c.textAlign = "center"; c.textBaseline = "middle";
  c.fillStyle = "#1b1b22"; c.fillText(word, 0, 0); c.restore();
}

function halftone(c, w, h, colour, time, gap) {
  c.fillStyle = colour;
  for (let y = 0; y < h + gap; y += gap) for (let x = (Math.round(y / gap) % 2) * gap * 0.5; x < w + gap; x += gap) {
    const r = gap * 0.42 * Math.max(0, (y / h) * 0.9 - 0.12 + 0.12 * Math.sin(x * 0.008 + time * 0.5));
    if (r > 0.4) { disc(c, x, y, r); c.fill(); }
  }
}

function rays(c, x, y, far, time, colour) {
  for (let n = 0; n < 18; n += 1) { const a = (n / 18) * TURN + time * 0.02, b = a + TURN / 36; shape(c, colour, [x, y], [x + Math.cos(a) * far, y + Math.sin(a) * far], [x + Math.cos(b) * far, y + Math.sin(b) * far]); }
}

const WORDS = [["WOOSH!", "#ffb8b2"], ["ZAP!", "#a9dcff"], ["PUF!", "#ffd95a"]];
function comic(c, w, h, time) {
  fill(c, w, h, "#fff6cf", "#ffefad");
  rays(c, w / 2, h * 0.16, w + h, time, "rgba(255, 255, 255, .6)");
  halftone(c, w, h, "rgba(255, 170, 60, .3)", time, 15);
  [[0.29, 0.11], [0.91, 0.13], [0.34, 0.89]].forEach(([x, y], n) => {
    const beat = 1 + 0.06 * Math.sin(time * 2.2 + n * 2);
    burst(c, x * w, y * h, Math.min(w, h) * 0.09 * beat, n + time * 0.05, WORDS[n][1]); shout(c, WORDS[n][0], x * w, y * h, Math.min(w, h) * 0.046 * beat, -0.14 + n * 0.1);
  });
}

function hero(c, w, h, time) {
  fill(c, w, h, "#7fc8f5", "#d4eefc"); halftone(c, w, h, "rgba(255, 255, 255, .6)", time, 9);
  const shift = loop(time * 0.05) * w;
  for (const from of [-shift, w - shift]) { c.save(); c.translate(from, 0); c.fillStyle = "#33406b"; blocks.slice(0, 12).forEach((one, n) => c.fillRect((n * w) / 12, h - one.tall * h * 1.6, w / 12 + 1, h)); c.restore(); }
  c.save(); c.translate(w * 0.5, h * 0.42 + Math.sin(time * 1.8) * 4); c.rotate(-0.08);
  c.strokeStyle = "#1b1b22"; c.lineWidth = 1.6; c.lineJoin = "round";
  const ink = (colour, ...points) => { shape(c, colour, ...points); c.stroke(); };
  const flap = Math.sin(time * 8) * 4;
  ink("#e23b3b", [8, -5], [-24, -14 + flap], [-39, -3 - flap], [-26, 5 + flap], [6, 4]);
  ink("#2b62c9", [-24, 1], [10, -5], [12, 5], [-24, 6]); ink("#ffd23c", [9, -5], [32, -5], [32, 0], [10, 3]);
  dot(c, "#f0bd94", 15, -8, 6.6); c.stroke(); shape(c, "#1b1b22", [10, -11], [21.5, -11], [21.5, -7], [10, -7]); dot(c, "#fff", 18, -9, 1.3);
  dot(c, "#e23b3b", 33, -2.5, 3.8); c.stroke(); c.restore();
}

/* Arcade: small pictures made of squares */

const ROBOT = ["..gggg..", ".gggggg.", ".gkggkg.", ".gggggg.", "..gggg..", "gggggggg", "g.gggg.g", "..g..g..", ".gg..gg."];
const COIN = [".yyy.", "yywyy", "ywyyy", "yyyyy", ".yyy."];
const HEART = [".pp.pp.", "ppppppp", "ppppppp", ".ppppp.", "..ppp..", "...p..."];
const GHOUL = ["..cccc..", ".cccccc.", "cckcckcc", "cccccccc", ".cc..cc.", "c......c"];
const PAINT = { g: "#5dff9b", k: "#0a0a14", y: "#ffd84a", w: "#fff6c8", p: "#ff5fa8", c: "#6cc8ff" };
function pixels(c, picture, x, y, s) {
  picture.forEach((row, n) => [...row].forEach((mark, m) => { if (mark !== ".") { c.fillStyle = PAINT[mark]; c.fillRect(Math.round(x) + m * s, Math.round(y) + n * s, s, s); } }));
}
const hop = (time) => Math.max(0, Math.sin(time * 3.2));

function ground(c, w, h, base, s, shift) {
  c.fillStyle = "#2a2358"; c.fillRect(0, base, w, h);
  c.fillStyle = "#6a55e0"; c.fillRect(0, base, w, s);
  c.fillStyle = "#3d3485";
  for (let x = -(shift % (s * 8)); x < w; x += s * 8) { c.fillRect(x, base + s * 2, s * 6, s * 2); c.fillRect(x + s * 4, base + s * 5, s * 6, s * 2); }
}

function arcade(c, w, h, time) {
  c.fillStyle = "#0a0a14"; c.fillRect(0, 0, w, h);
  c.fillStyle = "rgba(106, 85, 224, .15)";
  for (let x = 0; x < w; x += 40) c.fillRect(x, 0, 1, h);
  for (let y = 0; y < h; y += 40) c.fillRect(0, y, w, 1);
  for (const s of sparks) { c.fillStyle = Math.sin(time * 2 + s.a) > 0 ? "#8d86c9" : "#3a3566"; c.fillRect(Math.round(s.x * w), Math.round(s.y * h), 3, 3); }
  const base = h - 34, step = Math.floor(time * 2) % 2;
  ground(c, w, h, base, 4, 0);
  for (let n = 0; n < 3; n += 1) pixels(c, HEART, 16 + n * 34, 16, 4);
  for (let n = 0; n < 4; n += 1) pixels(c, GHOUL, w - 190 + n * 44 + step * 6, 18 + (n % 2) * 8, 4);
  const x = loop(time * 0.05) * (w + 120) - 60;
  for (const part of [0.05, 0.3, 0.36, 0.42, 0.6, 0.66, 0.72, 0.94]) { const at = part * w; if (at > x + 24) pixels(c, COIN, at, base - 44 - step * 4, 4); }
  pixels(c, ROBOT, x, base - 36 - hop(time) * 26, 4);
}

function arcadeSmall(c, w, h, time) {
  c.fillStyle = "#0a0a14"; c.fillRect(0, 0, w, h);
  for (const s of sparks.slice(0, 24)) { c.fillStyle = "#5a5396"; c.fillRect(Math.round(loop(s.x - time * 0.03) * w), Math.round(s.y * h * 0.7), 2, 2); }
  const base = h - 15, move = loop(time * 0.35);
  ground(c, w, h, base, 2, Math.floor(time * 40));
  for (let n = 0; n < 4; n += 1) { const at = (n + 1 - move) * (w / 3); if (at > w * 0.3) pixels(c, COIN, at, base - 32, 3); }
  pixels(c, GHOUL, w * 0.78, base - 18 - Math.floor(time * 3) % 2 * 3, 3);
  pixels(c, ROBOT, w * 0.22, base - 27 - hop(time * 1.2) * 15, 3);
}

export const LARGE_TALES = { wizard, chase: garden, pink, comic, arcade };
export const SMALL_TALES = { wizard: cauldron, chase: chaseSmall, pink: pinkSmall, comic: hero, arcade: arcadeSmall };
