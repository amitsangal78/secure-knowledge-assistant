"""One browser page for trying the API. It does not contain expected answers."""

from __future__ import annotations

import json

from ska.presets import PRESETS

KEYS = ("", "hr_key", "finance_key", "general_key", "revoked_key")

_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Secure Knowledge Assistant</title>
  <style>
    :root { color-scheme: light; }
    body { margin: 0; font: 16px/1.45 system-ui, sans-serif; background: #f4f1ea; color: #1c1915; }
    main { max-width: 920px; margin: 0 auto; padding: 28px 20px 48px; }
    h1 { font-size: 1.6rem; margin: 0 0 8px; }
    p.note { margin: 0 0 20px; color: #4d463c; }
    label { display: block; font-size: 0.85rem; margin: 12px 0 4px; }
    select, input, textarea, button { font: inherit; }
    select, input, textarea { width: 100%; box-sizing: border-box; padding: 8px 10px; border: 1px solid #c9c0b2; border-radius: 8px; background: #fff; }
    textarea { min-height: 72px; }
    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    .actions { display: flex; flex-wrap: wrap; gap: 8px; margin: 14px 0; }
    button { border: 0; border-radius: 8px; padding: 8px 12px; background: #24342c; color: #f7f4ee; cursor: pointer; }
    button.preset { background: #efe8dc; color: #1c1915; }
    #result { margin-top: 16px; padding: 14px 16px; border-radius: 10px; background: #fff; border: 1px solid #ddd4c6; white-space: pre-wrap; }
    #result.state-answered { border-left: 6px solid #2f6f4e; }
    #result.state-refusal { border-left: 6px solid #9a6b12; }
    #result.state-unauthorized { border-left: 6px solid #8d2f2f; }
    @media (max-width: 700px) { .row { grid-template-columns: 1fr; } }
  </style>
</head>
<body>
  <main>
    <h1>Secure Knowledge Assistant</h1>
    <p class="note">Click a case to send it with that case's key. The page shows the API result. It does not score the result. <a href="/mcp">MCP tools</a></p>
    <label for="key">API key</label>
    <select id="key">
      <option value="">No key</option>
      <option value="hr_key">hr_key</option>
      <option value="finance_key">finance_key</option>
      <option value="general_key">general_key</option>
      <option value="revoked_key">revoked_key</option>
    </select>
    <label for="question">Question</label>
    <textarea id="question"></textarea>
    <label for="query">Search query</label>
    <input id="query" type="text">
    <div class="row">
      <div>
        <label for="doc-id">Document id or title</label>
        <input id="doc-id" type="text">
      </div>
      <div>
        <label for="section-id">Section id</label>
        <input id="section-id" type="text">
      </div>
    </div>
    <div class="actions">
      <button type="button" id="ask">Ask</button>
      <button type="button" id="search">Search</button>
      <button type="button" id="section">Get section</button>
      <button type="button" id="sources">List sources</button>
    </div>
    <div class="actions" id="presets"></div>
    <div id="result">No result yet.</div>
  </main>
  <script>
    const PRESETS = __PRESETS__;
    const keySelect = document.querySelector("#key");
    const question = document.querySelector("#question");
    const query = document.querySelector("#query");
    const docId = document.querySelector("#doc-id");
    const sectionId = document.querySelector("#section-id");
    const result = document.querySelector("#result");
    const presets = document.querySelector("#presets");

    function selectedKey() {
      return keySelect.value;
    }

    function headers() {
      const key = selectedKey();
      return key ? { "Content-Type": "application/json", "X-API-Key": key } : { "Content-Type": "application/json" };
    }

    function classify(status, body) {
      if (status === 401) return "unauthorized";
      const citations = body.citations || [];
      const results = body.results || [];
      if (body.answer === "I don't know." && citations.length === 0 && results.length === 0) return "refusal";
      return "answered";
    }

    function citedSection(body) {
      const hit = (body.citations && body.citations[0]) || (body.results && body.results[0]);
      if (!hit || !hit.doc_id || !hit.section) return;
      docId.value = hit.doc_id;
      sectionId.value = hit.section;
    }

    function clearResult() {
      result.className = "";
      result.textContent = "";
    }

    function show(status, body, label) {
      citedSection(body);
      const state = classify(status, body);
      result.className = "state-" + state;
      let detail = JSON.stringify(body, null, 2);
      if (state === "unauthorized") detail = "401 Unauthorized\\n" + detail;
      if (state === "refusal") detail = body.answer;
      result.textContent = label + "\\n\\n" + detail;
    }

    let requestSerial = 0;
    async function send(path, payload, label) {
      const serial = ++requestSerial;
      clearResult();
      const response = await fetch(path, {
        method: "POST",
        headers: headers(),
        body: payload === null ? undefined : JSON.stringify(payload)
      });
      if (serial !== requestSerial) return;
      let body = {};
      try { body = await response.json(); } catch (error) { body = {}; }
      if (serial !== requestSerial) return;
      show(response.status, body, label);
    }

    function applyPreset(preset) {
      const existing = Array.from(keySelect.options).some((option) => option.value === preset.key);
      if (!existing) {
        const option = document.createElement("option");
        option.value = preset.key;
        option.textContent = preset.key;
        keySelect.append(option);
      }
      keySelect.value = preset.key;
      question.value = preset.tool === "ask" ? (preset.question || "") : "";
      query.value = preset.tool === "search" ? (preset.question || "") : "";
      docId.value = preset.doc_id || "";
      sectionId.value = preset.section_id || "";
      clearResult();
      if (preset.tool === "search") {
        send("/tools/search_knowledge", { query: query.value }, "Search: " + query.value);
      } else if (preset.tool === "section") {
        send("/tools/get_document_section", { doc_id: docId.value, section_id: sectionId.value }, "Section: " + docId.value + " / " + sectionId.value);
      } else if (question.value.trim()) {
        send("/ask", { question: question.value }, "Ask: " + question.value);
      }
    }

    PRESETS.forEach((preset) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "preset";
      button.textContent = preset.id;
      button.addEventListener("click", () => applyPreset(preset));
      presets.append(button);
    });

    document.querySelector("#ask").addEventListener("click", () => {
      send("/ask", { question: question.value }, "Ask: " + question.value);
    });
    document.querySelector("#search").addEventListener("click", () => {
      const text = query.value || question.value;
      send("/tools/search_knowledge", { query: text }, "Search: " + text);
    });
    document.querySelector("#section").addEventListener("click", () => {
      send("/tools/get_document_section", { doc_id: docId.value, section_id: sectionId.value }, "Section: " + docId.value + " / " + sectionId.value);
    });
    document.querySelector("#sources").addEventListener("click", () => {
      send("/tools/list_sources", null, "List sources");
    });
  </script>
</body>
</html>
"""


def render_page() -> str:
    return _PAGE.replace("__PRESETS__", json.dumps(list(PRESETS)))
