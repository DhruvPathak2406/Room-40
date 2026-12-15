/* global chrome */
"use strict";

let initialization;
async function initialize() {
  const saved = await chrome.storage.local.get(["installation", "warningCount", "events", "complaintCreated", "migrated"]);
  let installation = saved.installation;
  if (!installation) {
    installation = crypto.randomUUID();
    await chrome.storage.local.set({ installation });
  }
  const legacy = !saved.migrated && Number.isSafeInteger(saved.warningCount) ? {
    version: 1,
    warningCount: saved.warningCount,
    complaintCreated: saved.complaintCreated === true,
    events: Array.isArray(saved.events) ? saved.events : []
  } : null;
  await request({ installation, action: "report", legacy });
  if (!saved.migrated) await chrome.storage.local.set({ migrated: true });
  return installation;
}

async function request(data) {
  const response = await fetch("http://127.0.0.1:8765/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
    signal: AbortSignal.timeout(5000)
  });
  if (!response.ok) throw new Error(`Python service error (HTTP ${response.status}). Check its console.`);
  return response.json();
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (!message || !["report", "check", "submit"].includes(message.action)) return;
  const extensionPage = sender.url && sender.url.startsWith(chrome.runtime.getURL(""));
  const chatPage = sender.url && new URL(sender.url).origin === "https://chatgpt.com";
  if ((!extensionPage && !chatPage) || (chatPage && message.action !== "submit")) {
    sendResponse({ ok: false, error: "Unauthorized request" });
    return;
  }
  if (!initialization) initialization = initialize().catch((error) => { initialization = null; throw error; });
  initialization.then((installation) => request({ installation, action: message.action, text: message.text || "" }))
    .then((data) => sendResponse({ ok: true, data }))
    .catch((error) => {
      console.error("Local screening service error:", error);
      sendResponse({ ok: false, error: error.message.startsWith("Python service error")
        ? error.message : "Cannot reach the local Python service. Start it and try again." });
    });
  return true;
});
