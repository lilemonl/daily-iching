from __future__ import annotations

from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from urllib.parse import urlparse

from iching_app import build_result, parse_time_str


def refine_output(primary: dict, followup: str) -> str:
    if not followup.strip():
        return "未提供二次输出要求，可在输入框补充你想要的风格或关注点。"
    return (
        f"二次输出要求：{followup}\n"
        f"基于本次主卦「{primary['base_title']}」与变卦「{primary['changed_title']}」，"
        "建议把行动拆成三步：\n"
        "1) 先确定一个本周可执行的小目标；\n"
        "2) 用主卦给出的方向做主线推进；\n"
        "3) 用变卦提示做风险预案与节奏调整。\n"
        "如果你愿意，我可以继续按这个要求生成更具体的日计划/周计划。"
    )


INDEX_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>易经起卦 Demo</title>
  <style>
    body { font-family: Arial, sans-serif; max-width: 920px; margin: 24px auto; padding: 0 12px; line-height: 1.5; }
    .card { border: 1px solid #ddd; border-radius: 10px; padding: 16px; margin-bottom: 14px; }
    label { display: block; margin: 10px 0 4px; font-weight: 600; }
    input, textarea, button { width: 100%; box-sizing: border-box; font-size: 14px; }
    input, textarea { border: 1px solid #ccc; border-radius: 8px; padding: 10px; }
    textarea { min-height: 90px; }
    button { border: none; background: #2563eb; color: white; border-radius: 8px; padding: 10px 14px; margin-top: 10px; cursor: pointer; }
    button:hover { background: #1d4ed8; }
    pre { white-space: pre-wrap; word-break: break-word; background: #fafafa; border: 1px solid #eee; border-radius: 8px; padding: 10px; }
  </style>
</head>
<body>
  <h1>易经起卦与二次输出</h1>
  <div class="card">
    <label>问题（可选）</label>
    <input id="question" placeholder="例如：我该不该换工作" />

    <label>指定时间（可选）</label>
    <input id="time" placeholder="例如：2026-03-24 23:25" />

    <label>二次输出要求（可选）</label>
    <textarea id="followup" placeholder="例如：请用更具体的周计划形式输出"></textarea>

    <button id="runBtn">生成结果</button>
  </div>

  <div class="card">
    <h3>主输出</h3>
    <pre id="primary">等待生成...</pre>
  </div>

  <div class="card">
    <h3>二次输出</h3>
    <pre id="secondary">等待生成...</pre>
  </div>

  <script>
    const runBtn = document.getElementById("runBtn");
    const primaryEl = document.getElementById("primary");
    const secondaryEl = document.getElementById("secondary");

    runBtn.addEventListener("click", async () => {
      const payload = {
        question: document.getElementById("question").value,
        time: document.getElementById("time").value,
        followup: document.getElementById("followup").value
      };

      primaryEl.textContent = "生成中...";
      secondaryEl.textContent = "生成中...";
      try {
        const resp = await fetch("/api/divine", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "请求失败");

        primaryEl.textContent = [
          `起卦时间: ${data.primary.time}`,
          `主卦: ${data.primary.base_title} | ${data.primary.base_desc}`,
          `变卦: ${data.primary.changed_title} | ${data.primary.changed_desc}`,
          "",
          "六爻（自下而上）:",
          ...data.primary.lines,
          "",
          "解卦:",
          data.primary.interpretation
        ].join("\\n");
        secondaryEl.textContent = data.secondary;
      } catch (err) {
        primaryEl.textContent = String(err);
        secondaryEl.textContent = "生成失败";
      }
    });
  </script>
</body>
</html>
"""


class AppHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict, status: int = 200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path != "/":
            self.send_error(404, "Not Found")
            return
        body = INDEX_HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/divine":
            self.send_error(404, "Not Found")
            return

        content_len = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(content_len) if content_len else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
            question = str(payload.get("question", "")).strip()
            time_str = str(payload.get("time", "")).strip()
            followup = str(payload.get("followup", "")).strip()

            now = parse_time_str(time_str) if time_str else datetime.now()
            primary = build_result(now, question=question)
            secondary = refine_output(primary, followup)
            self._send_json({"primary": primary, "secondary": secondary})
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=400)
        except Exception as exc:  # noqa: BLE001
            self._send_json({"error": f"internal error: {exc}"}, status=500)


def main():
    host, port = "127.0.0.1", 8000
    server = HTTPServer((host, port), AppHandler)
    print(f"Server running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
