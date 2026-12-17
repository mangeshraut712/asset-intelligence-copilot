const records = [
  [
    "INS-0001-0203 · 15 OCT 2026",
    "How warm was the wellhead?",
    "Only 3.2 °C above air temperature. The T200 production rule uses a 15 °C difference. The bars compare temperatures on a 0–30 °C scale.",
    [
      ["Wellhead", "25.6 °C", 85.33],
      ["Air", "22.4 °C", 74.67],
    ],
  ],
  [
    "WELL-0001 · OCT 2022 – OCT 2026",
    "How much oil spilled?",
    "The six confirmed spills totaled 15.1 barrels. Correction CTX-0001-001 excluded detection INS-0001-0070.",
    [
      ["Detected", "7", 100],
      ["Confirmed", "6", 85.71],
    ],
  ],
  [
    "NORTHEAST BLOCK 7 · JUN – OCT 2026",
    "Which wells lost the most time?",
    "Each non-producing weekly inspection accounts for seven days. Well 0121 had a gearbox leak, valve service and a prime mover failure.",
    [
      ["WELL-0121", "49 days", 100],
      ["WELL-0107", "42 days", 85.71],
      ["WELL-0138", "42 days", 85.71],
    ],
  ],
];
function select(i) {
  const [date, q, a, rows] = records[i];
  document.querySelector("#date").textContent = date;
  document.querySelector("#question").textContent = q;
  document.querySelector("#answer").textContent = a;
  document.querySelector("#chart").innerHTML = rows
    .map(
      ([k, v, w]) =>
        `<div><span class="row"><code>${k}</code><b>${v}</b></span><i style="width:${w}%"></i></div>`,
    )
    .join("");
  document
    .querySelectorAll("button")
    .forEach((b, j) => b.setAttribute("aria-pressed", String(i === j)));
}
document
  .querySelectorAll("button")
  .forEach((b, i) => (b.onclick = () => select(i)));
select(0);
