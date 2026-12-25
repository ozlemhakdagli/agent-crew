// The moving picture behind the crew map, and the small one at the foot of the menu. One painter for each theme.

const TURN = Math.PI * 2;
const still = matchMedia("(prefers-reduced-motion: reduce)");

/** The same "random" numbers every time, so the picture does not jump when it is drawn again. */
function dice(seed) {
  return () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
}
const many = (count, seed, make) => { const next = dice(seed); return Array.from({ length: count }, () => make(next)); };

const bubbles = many(46, 7, (r) => ({ x: r(), y: r(), size: 1.5 + r() * 5, speed: 0.012 + r() * 0.03, sway: r() * TURN }));
const fish = many(7, 23, (r) => ({ x: r(), y: 0.25 + r() * 0.6, size: 7 + r() * 9, speed: (0.008 + r() * 0.014) * (r() < 0.5 ? -1 : 1), hue: r() }));
const weeds = many(26, 41, (r) => ({ x: r(), height: 0.06 + r() * 0.13, lean: r() * TURN }));
const stars = many(190, 11, (r) => ({ x: r(), y: r(), size: 0.4 + r() * 1.5, glow: r() * TURN, warm: r() < 0.15 }));
const trees = many(44, 5, (r) => ({ x: r(), height: 0.16 + r() * 0.2, row: Math.floor(r() * 3) }));
const flies = many(34, 17, (r) => ({ x: r(), y: 0.2 + r() * 0.75, a: r() * TURN, b: r() * TURN, size: 1.2 + r() * 1.6 }));

function fill(c, w, h, ...colours) {
  const paint = c.createLinearGradient(0, 0, 0, h);
  colours.forEach((colour, n) => paint.addColorStop(n / (colours.length - 1), colour));
  c.fillStyle = paint;
  c.fillRect(0, 0, w, h);
}
function disc(c, x, y, r) { c.beginPath(); c.arc(x, y, Math.max(r, 0), 0, TURN); }

function sea(c, w, h, time) {
  fill(c, w, h, "#12516a", "#0c3a52", "#08202f");
  c.save();
  c.globalCompositeOperation = "lighter";
  for (let n = 0; n < 6; n += 1) {
    const x = w * (0.08 + n * 0.17) + Math.sin(time * 0.18 + n) * 24;
    const ray = c.createLinearGradient(0, 0, 0, h * 0.85);
    ray.addColorStop(0, `rgba(130, 225, 235, ${0.09 + 0.03 * Math.sin(time * 0.5 + n * 2)})`);
    ray.addColorStop(1, "rgba(130, 225, 235, 0)");
    c.fillStyle = ray;
    c.beginPath(); c.moveTo(x, 0); c.lineTo(x + 34, 0); c.lineTo(x + 130, h); c.lineTo(x - 10, h); c.fill();
  }
  c.restore();
  for (const f of fish) {
    const x = (((f.x + time * f.speed) % 1.2) + 1.2) % 1.2 * w - 0.1 * w;
    const y = f.y * h + Math.sin(time + f.x * 9) * 6;
    const s = f.size, way = Math.sign(f.speed);
    c.fillStyle = f.hue < 0.5 ? "rgba(255, 176, 120, .5)" : "rgba(150, 225, 230, .42)";
    c.beginPath(); c.ellipse(x, y, s, s * 0.45, 0, 0, TURN); c.fill();
    c.beginPath(); c.moveTo(x - way * s * 0.8, y); c.lineTo(x - way * s * 1.6, y - s * 0.45); c.lineTo(x - way * s * 1.6, y + s * 0.45); c.fill();
  }
  c.lineCap = "round";
  for (const weed of weeds) {
    const x = weed.x * w, top = h - weed.height * h, sway = Math.sin(time * 0.7 + weed.lean) * 11;
    c.strokeStyle = "rgba(38, 122, 112, .75)"; c.lineWidth = 4;
    c.beginPath(); c.moveTo(x, h); c.quadraticCurveTo(x - sway, (h + top) / 2, x + sway, top); c.stroke();
  }
  for (const b of bubbles) {
    const y = ((b.y - time * b.speed) % 1 + 1) % 1;
    c.strokeStyle = `rgba(190, 240, 245, ${0.15 + 0.4 * y})`; c.lineWidth = 1;
    disc(c, b.x * w + Math.sin(time + b.sway) * 7, y * h, b.size); c.stroke();
  }
}

function planet(c, x, y, r, light, dark) {
  const paint = c.createRadialGradient(x - r * 0.4, y - r * 0.4, r * 0.1, x, y, r);
  paint.addColorStop(0, light); paint.addColorStop(1, dark);
  c.fillStyle = paint; disc(c, x, y, r); c.fill();
}

function space(c, w, h, time) {
  fill(c, w, h, "#120f2b", "#1a1440", "#0c0a1d");
  for (const [x, y, r, colour] of [[0.2, 0.3, 0.4, "rgba(120, 80, 220, .22)"], [0.85, 0.7, 0.45, "rgba(220, 90, 150, .13)"]]) {
    const cloud = c.createRadialGradient(x * w, y * h, 0, x * w, y * h, r * w);
    cloud.addColorStop(0, colour); cloud.addColorStop(1, "rgba(0, 0, 0, 0)");
    c.fillStyle = cloud; c.fillRect(0, 0, w, h);
  }
  for (const s of stars) {
    c.fillStyle = s.warm ? "#ffd9a3" : "#e6e2ff"; c.globalAlpha = 0.35 + 0.5 * Math.abs(Math.sin(time * 0.6 + s.glow));
    disc(c, s.x * w, s.y * h, s.size); c.fill();
  }
  c.globalAlpha = 1;
  c.strokeStyle = "rgba(170, 160, 255, .13)"; c.lineWidth = 1;
  for (const r of [0.22, 0.4, 0.6]) { c.beginPath(); c.ellipse(w / 2, h * 0.14, w * r, h * r * 0.95, 0, 0, TURN); c.stroke(); }
  const size = Math.min(w, h);
  planet(c, w * 0.93, h * 0.16, size * 0.075, "#ffc48a", "#9a4a52");
  c.strokeStyle = "rgba(255, 214, 170, .55)"; c.lineWidth = Math.max(1.5, size * 0.007);
  c.beginPath(); c.ellipse(w * 0.93, h * 0.16, size * 0.13, size * 0.03, -0.35, 0, TURN); c.stroke();
  planet(c, w * 0.06, h * 0.9, size * 0.11, "#8fa4ff", "#2c2a72");
  const angle = time * 0.25; planet(c, w * 0.06 + Math.cos(angle) * size * 0.19, h * 0.9 + Math.sin(angle) * size * 0.07, size * 0.018, "#fff", "#8a86b8");
  const flight = (time % 9) / 1.1;
  if (flight < 1) {
    const x = w * (0.2 + flight * 0.5), y = h * (0.08 + flight * 0.28);
    const tail = c.createLinearGradient(x - 90, y - 50, x, y);
    tail.addColorStop(0, "rgba(255, 255, 255, 0)"); tail.addColorStop(1, `rgba(255, 255, 255, ${0.9 * (1 - flight)})`);
    c.strokeStyle = tail; c.lineWidth = 2; c.beginPath(); c.moveTo(x - 90, y - 50); c.lineTo(x, y); c.stroke();
  }
}

function forest(c, w, h, time) {
  fill(c, w, h, "#1d3a2f", "#1f4231", "#10231a");
  const size = Math.min(w, h);
  const moon = c.createRadialGradient(w * 0.86, h * 0.16, 0, w * 0.86, h * 0.16, size * 0.42);
  moon.addColorStop(0, "rgba(255, 238, 190, .38)"); moon.addColorStop(1, "rgba(255, 238, 190, 0)");
  c.fillStyle = moon; c.fillRect(0, 0, w, h);
  c.fillStyle = "#fbeec4"; disc(c, w * 0.86, h * 0.16, size * 0.05); c.fill();
  ["#2a5a41", "#1e4632", "#143224"].forEach((colour, row) => {
    const ground = h * (0.8 + row * 0.08);
    c.fillStyle = colour;
    c.beginPath(); c.moveTo(0, h);
    for (let x = 0; x <= w + 20; x += 20) c.lineTo(x, ground + Math.sin(x * 0.008 + row * 2) * 11);
    c.lineTo(w, h); c.fill();
    for (const tree of trees) if (tree.row === row) {
      const x = tree.x * w + Math.sin(time * 0.4 + tree.x * 20) * 1.2, tall = tree.height * h, wide = tall * 0.24;
      for (const [from, scale] of [[0, 1], [0.28, 0.78], [0.54, 0.54]]) {
        const base = ground + 8 - tall * from;
        c.beginPath(); c.moveTo(x - wide * scale, base); c.lineTo(x, base - tall * 0.46); c.lineTo(x + wide * scale, base); c.fill();
      }
    }
  });
  for (const f of flies) {
    const x = f.x * w + Math.sin(time * 0.35 + f.a) * 38, y = f.y * h + Math.cos(time * 0.28 + f.b) * 24;
    const glow = 0.25 + 0.75 * Math.max(0, Math.sin(time * 0.9 + f.a));
    c.fillStyle = `rgba(250, 226, 120, ${glow * 0.2})`; disc(c, x, y, f.size * 4.5); c.fill();
    c.fillStyle = `rgba(255, 240, 160, ${glow})`; disc(c, x, y, f.size); c.fill();
  }
}

function waves(c, w, h, time, y, colour, phase) {
  c.fillStyle = colour; c.beginPath(); c.moveTo(0, h);
  for (let x = 0; x <= w; x += 6) c.lineTo(x, y + Math.sin(x * 0.05 + time * 1.1 + phase) * 2.4);
  c.lineTo(w, h); c.fill();
}

function boat(c, w, h, time) {
  fill(c, w, h, "#0f2f42", "#1a5468");
  c.fillStyle = "#f7e7b4"; disc(c, w * 0.88, h * 0.24, 6); c.fill();
  waves(c, w, h, time, h * 0.62, "#1c6f7c", 0);
  c.save(); c.translate(w * 0.28, h * 0.6 + Math.sin(time * 1.1) * 1.8); c.rotate(Math.sin(time * 0.9) * 0.04);
  c.fillStyle = "#e9f3f4"; c.beginPath(); c.moveTo(-19, 0); c.lineTo(21, 0); c.lineTo(13, 10); c.lineTo(-13, 10); c.fill();
  c.fillStyle = "#3cc6c0"; c.beginPath(); c.moveTo(1, -34); c.lineTo(1, -3); c.lineTo(-17, -3); c.fill();
  c.fillStyle = "#8ee3dd"; c.beginPath(); c.moveTo(4, -28); c.lineTo(4, -3); c.lineTo(18, -3); c.fill();
  c.restore();
  const x = w * 0.67, y = h * 0.56 + Math.sin(time * 1.4) * 2.4;
  c.fillStyle = "#a07be8"; c.strokeStyle = "#a07be8"; c.lineWidth = 4.5; c.lineCap = "round";
  for (let n = -2; n <= 2; n += 1) {
    c.beginPath(); c.moveTo(x + n * 5, y + 6); c.quadraticCurveTo(x + n * 8, y + 14, x + n * 9 + Math.sin(time * 2 + n) * 3, y + 19); c.stroke();
  }
  c.beginPath(); c.ellipse(x, y, 14, 13, 0, 0, TURN); c.fill();
  c.fillStyle = "#fff"; disc(c, x - 5, y - 1, 3.6); c.fill(); disc(c, x + 5, y - 1, 3.6); c.fill();
  c.fillStyle = "#1d1433"; disc(c, x - 4.4, y - 0.6, 1.8); c.fill(); disc(c, x + 5.6, y - 0.6, 1.8); c.fill();
  waves(c, w, h, time, h * 0.8, "rgba(19, 79, 96, .94)", 2);
}

function rocket(c, w, h, time) {
  fill(c, w, h, "#17133a", "#0e0c22");
  for (const s of stars.slice(0, 46)) {
    c.fillStyle = `rgba(230, 226, 255, ${0.3 + 0.6 * Math.abs(Math.sin(time * 0.7 + s.glow))})`;
    disc(c, (((s.x - time * 0.012 * s.size) % 1) + 1) % 1 * w, s.y * h, s.size * 0.8); c.fill();
  }
  planet(c, w * 0.85, h * 0.34, 12, "#ffc48a", "#9a4a52");
  c.strokeStyle = "rgba(255, 214, 170, .7)"; c.lineWidth = 1.6; c.beginPath(); c.ellipse(w * 0.85, h * 0.34, 20, 5, -0.35, 0, TURN); c.stroke();
  c.save(); c.translate(w * 0.4, h * 0.54 + Math.sin(time * 1.3) * 2.6); c.rotate(1.25);
  const flame = 12 + Math.sin(time * 14) * 3.5;
  c.fillStyle = "#ffb454"; c.beginPath(); c.moveTo(-5, 15); c.lineTo(5, 15); c.lineTo(0, 15 + flame); c.fill();
  c.fillStyle = "#a99bff"; c.beginPath(); c.moveTo(-7, 5); c.lineTo(-14, 17); c.lineTo(-5, 14); c.fill(); c.beginPath(); c.moveTo(7, 5); c.lineTo(14, 17); c.lineTo(5, 14); c.fill();
  c.fillStyle = "#f1efff"; c.beginPath(); c.moveTo(0, -23); c.quadraticCurveTo(11, -8, 7, 15); c.lineTo(-7, 15); c.quadraticCurveTo(-11, -8, 0, -23); c.fill();
  c.fillStyle = "#4d8dff"; disc(c, 0, -4, 4); c.fill();
  c.restore();
}

function owl(c, w, h, time) {
  forest(c, w, h, time);
  const x = w * 0.3, y = h * 0.47;
  c.strokeStyle = "#6b4a2f"; c.lineWidth = 5; c.lineCap = "round"; c.beginPath(); c.moveTo(0, h * 0.8); c.quadraticCurveTo(w * 0.2, h * 0.73, w * 0.5, h * 0.79); c.stroke();
  c.fillStyle = "#b98552"; c.beginPath(); c.ellipse(x, y, 13, 16, 0, 0, TURN); c.fill();
  c.beginPath(); c.moveTo(x - 12, y - 8); c.lineTo(x - 10, y - 21); c.lineTo(x - 2, y - 14); c.fill(); c.beginPath(); c.moveTo(x + 12, y - 8); c.lineTo(x + 10, y - 21); c.lineTo(x + 2, y - 14); c.fill();
  c.fillStyle = "#e9c99a"; c.beginPath(); c.ellipse(x, y + 5, 7.5, 9, 0, 0, TURN); c.fill();
  const blink = time % 5 < 0.16 ? 0.12 : 1;
  for (const side of [-5, 5]) {
    c.fillStyle = "#fff6dc"; c.beginPath(); c.ellipse(x + side, y - 6, 5, 5 * blink, 0, 0, TURN); c.fill();
    c.fillStyle = "#2a1b10"; c.beginPath(); c.ellipse(x + side + Math.sin(time * 0.6), y - 6, 2.3, 2.3 * blink, 0, 0, TURN); c.fill();
  }
  c.fillStyle = "#e8a33a"; c.beginPath(); c.moveTo(x - 2.5, y - 2); c.lineTo(x + 2.5, y - 2); c.lineTo(x, y + 3); c.fill();
}

const LARGE = { sea, space, forest };
const SMALL = { sea: boat, space: rocket, forest: owl };

/** Keep a canvas painted while it is on the page. Plain themes hide it. */
export function animate(canvas, small = false) {
  const c = canvas.getContext("2d");
  let painted = 0;
  const paint = (stamp) => {
    if (!canvas.isConnected) return;
    const painter = (small ? SMALL : LARGE)[document.documentElement.dataset.theme];
    canvas.hidden = !painter;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (painter && w && h && (stamp - painted > 32 || !painted)) {
      painted = stamp;
      const scale = Math.min(devicePixelRatio || 1, 2);
      if (canvas.width !== Math.round(w * scale) || canvas.height !== Math.round(h * scale)) {
        canvas.width = Math.round(w * scale); canvas.height = Math.round(h * scale);
      }
      c.setTransform(scale, 0, 0, scale, 0, 0);
      painter(c, w, h, still.matches ? 4 : stamp / 1000);
    }
    if (still.matches) setTimeout(() => requestAnimationFrame(paint), 1000);
    else requestAnimationFrame(paint);
  };
  requestAnimationFrame(paint);
}
