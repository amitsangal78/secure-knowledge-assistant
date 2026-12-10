"""Browser page that connects to the MCP server and lists its tools."""

from __future__ import annotations

_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MCP tools</title>
  <style>
    :root { color-scheme: light; }
    body { margin: 0; font: 16px/1.45 system-ui, sans-serif; background: #f4f1ea; color: #1c1915; }
    main { max-width: 920px; margin: 0 auto; padding: 28px 20px 48px; }
    h1 { font-size: 1.6rem; margin: 0 0 8px; }
    p.note { margin: 0 0 20px; color: #4d463c; }
    a { color: #24342c; }
    label { display: block; font-size: 0.85rem; margin: 12px 0 4px; }
    select, input, button { font: inherit; }
    select, input { width: 100%; box-sizing: border-box; padding: 8px 10px; border: 1px solid #c9c0b2; border-radius: 8px; background: #fff; }
    button { border: 0; border-radius: 8px; padding: 8px 12px; background: #24342c; color: #f7f4ee; cursor: pointer; }
    .tool { margin-top: 16px; padding: 14px 16px; border-radius: 10px; background: #fff; border: 1px solid #ddd4c6; }
    .tool h2 { font-size: 1.05rem; margin: 0 0 4px; }
    .tool p { margin: 0 0 8px; color: #4d463c; }
    #result { margin-top: 16px; padding: 14px 16px; border-radius: 10px; background: #fff; border: 1px solid #ddd4c6; white-space: pre-wrap; }
  </style>
</head>
<body>
  <main>
    <h1>MCP tools</h1>
    <p class="note">This page connects to the MCP server and lists its tools. The team comes from the API key. A tool argument never includes a team. <a href="/">Back to questions</a></p>
    <label for="key">API key</label>
    <select id="key">
      <option value="">No key</option>
      <option value="hr_key">hr_key</option>
      <option value="finance_key">finance_key</option>
      <option value="general_key" selected>general_key</option>
      <option value="revoked_key">revoked_key</option>
    </select>
    <div id="tools">Connecting to the MCP server…</div>
    <div id="result">No call yet.</div>
  </main>
  <script>
    const tools = document.querySelector("#tools");
    const result = document.querySelector("#result");
    const keySelect = document.querySelector("#key");

    function headers() {
      const headers = { "Content-Type": "application/json" };
      if (keySelect.value) headers["X-API-Key"] = keySelect.value;
      return headers;
    }

    function field(name) {
      const label = document.createElement("label");
      label.textContent = name;
      const input = document.createElement("input");
      input.type = "text";
      input.dataset.argument = name;
      label.append(input);
      return label;
    }

    function render(listed) {
      tools.textContent = "";
      listed.forEach((tool) => {
        const card = document.createElement("section");
        card.className = "tool";
        const title = document.createElement("h2");
        title.textContent = tool.name + "(" + (tool.arguments.join(", ") || "none") + ")";
        const description = document.createElement("p");
        description.textContent = tool.description;
        card.append(title, description);
        tool.arguments.forEach((name) => card.append(field(name)));
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = "Call " + tool.name;
        button.addEventListener("click", () => callTool(card, tool.name));
        card.append(button);
        tools.append(card);
      });
    }

    async function callTool(card, name) {
      const arguments_ = {};
      card.querySelectorAll("input").forEach((input) => {
        arguments_[input.dataset.argument] = input.value;
      });
      result.textContent = "Calling " + name + "…";
      const response = await fetch("/mcp/call", {
        method: "POST",
        headers: headers(),
        body: JSON.stringify({ name: name, arguments: arguments_ })
      });
      let body;
      try { body = await response.json(); }
      catch (error) { body = { detail: "The MCP call failed." }; }
      result.textContent = name + "\\n\\n" + JSON.stringify(body, null, 2);
    }

    fetch("/mcp/tools").then((response) => response.json()).then(render);
  </script>
</body>
</html>
"""


def render_mcp_page() -> str:
    return _PAGE
