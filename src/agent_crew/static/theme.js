// Runs before the first paint, so the saved theme never flashes another one.
const THEMES = ["sea", "space", "forest", "corporate", "modern", "wizard", "chase", "pink", "comic", "arcade"];
let saved = null;
try {
  saved = localStorage.getItem("theme");
} catch {
  /* storage is blocked */
}
document.documentElement.dataset.theme = THEMES.includes(saved) ? saved : "sea";
