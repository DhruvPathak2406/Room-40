/* global chrome */
(function () {
  "use strict";
  const editorSelector = "#prompt-textarea, #mobile-composer-prompt, textarea[name='prompt']";
  const sendSelector = 'button[data-testid="send-button"], button[aria-label="Send message"], button[data-testid="fruitjuice-send-button"]';
  let banner;
  let pending = false;
  let replaying = false;

  function showMessage(message) {
    if (!banner || !banner.isConnected) {
      banner = document.createElement("div");
      banner.setAttribute("role", "alert");
      Object.assign(banner.style, {
        position: "fixed", top: "16px", right: "16px", zIndex: "2147483647",
        maxWidth: "380px", padding: "14px", background: "#fff", color: "#222",
        border: "2px solid #444", borderRadius: "4px", font: "14px/1.5 Arial, sans-serif"
      });
      document.documentElement.appendChild(banner);
    }
    banner.textContent = message;
  }

  function textOf(editor) {
    return "value" in editor ? editor.value : editor.innerText;
  }

  function screen(event, editor, button, form) {
    if (!editor || replaying) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (pending) {
      showMessage("Please wait for the current prompt check.");
      return;
    }
    const text = textOf(editor) || "";
    pending = true;
    showMessage("Checking prompt with the local Python service...");
    const fail = (reason) => {
      pending = false;
      showMessage(`Prompt not sent. ${reason || "Start the local Python service and try again."}`);
    };
    try {
      chrome.runtime.sendMessage({ action: "submit", text }, (response) => {
        if (chrome.runtime.lastError || !response || !response.ok) {
          fail(response && response.error);
          return;
        }
        pending = false;
        const { matches, count, complaintCreated } = response.data;
        if (matches.length) {
          const complaint = complaintCreated ? " A complaint was simulated; nothing was sent to authorities." : "";
          showMessage(`Prompt blocked: ${matches.map((match) => match.label).join(", ")}. Warning ${count}.${complaint}`);
          return;
        }
        if (!editor.isConnected || textOf(editor) !== text) {
          showMessage("The prompt changed during screening. Please submit it again.");
          return;
        }
        const send = button && button.isConnected ? button : (form && form.querySelector(sendSelector));
        if (!send || send.disabled) {
          showMessage("Prompt checked, but the send button is unavailable. Please try again.");
          return;
        }
        banner.remove();
        replaying = true;
        try {
          send.click();
        } finally {
          replaying = false;
        }
      });
    } catch (error) {
      console.error("Could not check prompt:", error);
      fail();
    }
  }

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing || event.keyCode === 229) return;
    const editor = event.target instanceof Element ? event.target.closest(editorSelector) : null;
    if (!editor) return;
    const form = editor.closest("form");
    screen(event, editor, form && form.querySelector(sendSelector), form);
  }, true);

  document.addEventListener("click", (event) => {
    const button = event.target instanceof Element ? event.target.closest(sendSelector) : null;
    if (!button) return;
    const form = button.closest("form");
    const editor = (form && form.querySelector(editorSelector)) || document.querySelector(editorSelector);
    screen(event, editor, button, form);
  }, true);

  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement)) return;
    screen(event, form.querySelector(editorSelector), event.submitter || form.querySelector(sendSelector), form);
  }, true);
})();
