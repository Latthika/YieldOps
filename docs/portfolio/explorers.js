"use strict";

const byId = (id) => document.getElementById(id);
const elements = (selector) => [...document.querySelectorAll(selector)];
const add = (container, tag, text) => {
  const child = document.createElement(tag);
  child.textContent = text;
  container.append(child);
  return child;
};

for (const node of elements(".nodes a")) {
  node.addEventListener("click", (event) => {
    event.preventDefault();
    const target = byId(node.hash.slice(1));
    for (const detail of elements(".component-list details")) detail.open = detail === target;
    for (const link of elements(".nodes a")) link.removeAttribute("aria-current");
    node.setAttribute("aria-current", "true");
    target.querySelector("summary").focus();
  });
}

const fields = (container, labels, values) => {
  const list = add(container, "dl", "");
  for (let i = 0; i < labels.length; i += 1) {
    add(list, "dt", labels[i]);
    add(list, "dd", values[i]);
  }
};

byId("training").addEventListener("change", (event) => {
  const selected = event.target.value;
  const row = elements("#model-table tbody tr").find((item) => item.dataset.size === selected);
  const readout = byId("model-readout");
  readout.replaceChildren();
  const cells = [...row.cells].slice(1, 4);
  fields(readout, cells.map((cell) => cell.dataset.label), cells.map((cell) => cell.textContent));
  const details = byId("model-details");
  details.replaceChildren();
  const technical = [...row.cells].slice(4);
  fields(details, technical.map((cell) => cell.dataset.label), technical.map((cell) => cell.textContent));
  for (const point of elements(".curve circle")) point.classList.toggle("selected", point.dataset.size === selected);
});

function drawBar(container, label, value, fraction, secondary = false, selected = false) {
  const row = add(container, "div", "");
  row.className = ["bar", secondary ? "secondary" : "", selected ? "selected" : ""].join(" ");
  add(row, "span", label);
  add(row, "b", value);
  add(row, "i", "").style.setProperty("--size", (fraction * 100).toFixed(3) + "%");
}

function axis(container, left, right) {
  const scale = add(container, "div", "");
  scale.className = "axis";
  add(scale, "span", left);
  add(scale, "span", right);
}

const gpuMetrics = {
  tokens: ["Output tokens per second", "tok/s", 600, 1],
  requests: ["Completed requests per second", "req/s", 20, 2],
  e2e: ["p95 end-to-end latency", "s", 8, 3],
  ttft: ["p95 time to first token", "s", 7, 3],
  tpot: ["p95 time per output token", "s", 0.18, 3],
};

function updateGPU() {
  const prompt = byId("prompt").value;
  const scheduler = byId("scheduler").value;
  const concurrency = byId("concurrency").value;
  const metric = byId("metric").value;
  const [title, unit, max, digits] = gpuMetrics[metric];
  byId("gpu-chart-title").textContent = title;
  const chart = byId("gpu-bars");
  chart.replaceChildren();
  const candidates = elements("#gpu-table tbody tr").filter((row) => row.dataset.prompt === prompt);
  const selected = candidates.find((row) => row.dataset.scheduler === scheduler && row.dataset.concurrency === concurrency);
  for (const row of candidates) {
    const value = Number(row.dataset[metric]);
    const label = row.cells[0].textContent.split(" · ").slice(1).join(" · ");
    drawBar(chart, label, value.toFixed(digits) + " " + unit, value / max, row.dataset.scheduler === "cap4", row === selected);
  }
  axis(chart, "0", max + " " + unit);
  const readout = byId("gpu-readout");
  readout.replaceChildren();
  if (!selected) {
    add(readout, "h3", "Configuration unavailable");
    add(readout, "p", "The four-sequence cap was tested at concurrency 8 and 16 only.");
    return;
  }
  const tokens = Number(selected.dataset.tokens).toFixed(1);
  const p95 = Number(selected.dataset.e2e).toFixed(3);
  const [median] = selected.cells[6].textContent.split(" / ");
  add(readout, "p", tokens + " output tokens/s. End-to-end latency: " + median
    + " s median, " + p95 + " s p95. The five-second limit was "
    + (Number(selected.dataset.e2e) <= 5 ? "met." : "exceeded."));
}

for (const id of ["prompt", "scheduler", "concurrency", "metric"]) byId(id).addEventListener("change", updateGPU);

function updateDetection() {
  const scenario = byId("scenario").value;
  const row = elements("#detection-table tbody tr").find((item) => item.dataset.case === scenario);
  const total = Number(row.dataset.runs);
  const chart = byId("detection-bars");
  chart.replaceChildren();
  for (const [method, label] of [["mad", "Rolling alert"], ["fixed", "Fixed alert"]]) {
    const alarms = Number(row.dataset[method]);
    drawBar(chart, label, alarms + "/" + total, alarms / total, method === "fixed");
  }
  axis(chart, "0%", "100% of runs");
  const readout = byId("detection-readout");
  readout.replaceChildren();
  if (scenario === "normal") {
    add(readout, "p", "False alarms per request: rolling alert 10/390, fixed alert 0/390.");
  } else {
    add(readout, "p", "Missed trials: rolling alert " + (total - Number(row.dataset.mad))
      + " of " + total + ", fixed alert " + (total - Number(row.dataset.fixed)) + " of " + total + ".");
  }
}

byId("scenario").addEventListener("change", updateDetection);
byId("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(byId("commands").textContent);
    byId("copy-status").textContent = "Copied.";
  } catch {
    const selection = window.getSelection();
    const range = document.createRange();
    range.selectNodeContents(byId("commands"));
    selection.removeAllRanges();
    selection.addRange(range);
    byId("copy-status").textContent = "Commands selected. Copy with your keyboard.";
  }
});

updateGPU();
updateDetection();
for (const control of elements("[data-controls]")) control.hidden = false;
