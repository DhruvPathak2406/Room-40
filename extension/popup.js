/* global chrome */
"use strict";

const statusElement = document.getElementById("status");
const countElement = document.getElementById("count");
const thresholdElement = document.getElementById("threshold");
const eventsElement = document.getElementById("events");
const resultElement = document.getElementById("result");
let report;

async function call(action, text = "") {
  const response = await chrome.runtime.sendMessage({ action, text });
  if (!response || !response.ok) throw new Error(response ? response.error : "Service unavailable.");
  return response.data;
}

async function render() {
  try {
    report = await call("report");
    statusElement.textContent = "Python service connected.";
    countElement.textContent = String(report.warningCount);
    thresholdElement.textContent = report.complaintCreated
      ? "Complaint simulated after three warnings."
      : `${Math.max(0, 3 - report.warningCount)} warnings until a simulated complaint.`;
    eventsElement.replaceChildren();
    if (!report.events.length) eventsElement.textContent = "No activity yet.";
    for (const event of report.events) {
      const card = document.createElement("article");
      card.className = "event";
      const title = document.createElement("h3");
      title.textContent = event.subject;
      const time = document.createElement("time");
      time.textContent = new Date(event.at).toLocaleString();
      const body = document.createElement("p");
      body.textContent = event.body;
      card.append(title, time, body);
      eventsElement.appendChild(card);
    }
  } catch (error) {
    report = null;
    statusElement.textContent = error.message;
    countElement.textContent = "-";
    thresholdElement.textContent = "";
    eventsElement.textContent = "Activity unavailable.";
  }
}

document.getElementById("refresh").addEventListener("click", render);
document.getElementById("check").addEventListener("click", async () => {
  const text = document.getElementById("sample").value;
  if (!text.trim()) {
    resultElement.textContent = "Enter a prompt to check.";
    return;
  }
  try {
    const data = await call("check", text);
    resultElement.textContent = data.matches.length
      ? `Flagged: ${data.matches.map((match) => match.label).join(", ")}. No warning was recorded.`
      : "No known patterns found. This does not guarantee the prompt is safe.";
  } catch (error) {
    resultElement.textContent = error.message;
  }
});
document.getElementById("export").addEventListener("click", async () => {
  try {
    report = await call("report");
    const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "prompt-sentinel-report.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (error) {
    statusElement.textContent = error.message;
  }
});
render();
