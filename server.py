#!/usr/bin/env python3
"""衡准门户：静态站点 + QQ 邮箱 SMTP 发信。"""

from __future__ import annotations

import json
import smtplib
import ssl
from datetime import datetime, timezone, timedelta
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "server_config.json"
LABELS = {
    "kind": "申请类型",
    "name": "联系人",
    "title": "职务",
    "phone": "联系电话",
    "email": "工作邮箱",
    "org": "单位名称",
    "type": "实验室类型",
    "current": "目前管理方式",
    "volume": "样品规模",
    "priority": "最想先解决的事",
    "pilot": "试点科室",
    "need": "补充说明",
}


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(
            f"缺少 {CONFIG_PATH.name}，请复制 server_config.example.json 后填写 QQ 授权码"
        )
    with CONFIG_PATH.open(encoding="utf-8") as f:
        cfg = json.load(f)
    if not cfg.get("smtp_pass") or "授权码" in str(cfg.get("smtp_pass")):
        raise ValueError("请在 server_config.json 中填写 QQ 邮箱 SMTP 授权码")
    return cfg


def china_now() -> str:
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")


def build_body(data: dict) -> tuple[str, str]:
    lines = [f"{LABELS.get(k, k)}：{data.get(k) or '（未填）'}" for k in LABELS]
    lines.append(f"提交时间：{china_now()}")
    plain = "\n".join(lines)

    rows = "".join(
        f"<tr><td style='padding:8px 12px;border:1px solid #d7dee6;background:#f4f6f8;width:140px;'>{LABELS.get(k, k)}</td>"
        f"<td style='padding:8px 12px;border:1px solid #d7dee6;'>{data.get(k) or '（未填）'}</td></tr>"
        for k in LABELS
    )
    rows += (
        f"<tr><td style='padding:8px 12px;border:1px solid #d7dee6;background:#f4f6f8;'>提交时间</td>"
        f"<td style='padding:8px 12px;border:1px solid #d7dee6;'>{china_now()}</td></tr>"
    )
    html = f"""
    <div style="font-family:Arial,'Microsoft YaHei',sans-serif;font-size:14px;color:#1c2430;">
      <p style="margin:0 0 12px;">收到一条<strong>衡准 LIMS 共建试点</strong>申请：</p>
      <table style="border-collapse:collapse;width:100%;max-width:640px;">{rows}</table>
    </div>
    """
    return plain, html


def send_mail(cfg: dict, data: dict) -> None:
    org = data.get("org") or ""
    name = data.get("name") or ""
    subject = f"【衡准LIMS共建申请】{org} - {name}".strip(" -")
    plain, html = build_body(data)

    msg = MIMEMultipart("alternative")
    msg["From"] = cfg["smtp_user"]
    msg["To"] = cfg["mail_to"]
    msg["Subject"] = Header(subject, "utf-8")
    if data.get("email"):
        msg["Reply-To"] = data["email"]
    msg.attach(MIMEText(plain, "plain", "utf-8"))
    msg.attach(MIMEText(html, "html", "utf-8"))

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(cfg["smtp_host"], int(cfg["smtp_port"]), context=context) as server:
        server.login(cfg["smtp_user"], cfg["smtp_pass"])
        server.sendmail(cfg["smtp_user"], [cfg["mail_to"]], msg.as_string())


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        if urlparse(self.path).path == "/api/apply":
            self._json(204, {})
            return
        self.send_error(404)

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/apply":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
            if not isinstance(data, dict):
                raise ValueError("无效数据")
            cfg = load_config()
            send_mail(cfg, data)
            self._json(200, {"ok": True})
        except Exception as exc:  # noqa: BLE001 - 返回给前端可读错误
            self._json(500, {"ok": False, "error": str(exc)})

    def log_message(self, fmt: str, *args) -> None:
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))


def main() -> None:
    cfg = load_config()
    host = cfg.get("host", "0.0.0.0")
    port = int(cfg.get("port", 8080))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"衡准门户已启动：http://{host}:{port}")
    print("接口：POST /api/apply （QQ SMTP 发信）")
    server.serve_forever()


if __name__ == "__main__":
    main()
