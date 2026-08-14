#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""衡准门户：静态站点 + QQ 邮箱 SMTP 发信（兼容 Python 3.6+）。"""

import json
import os
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse

try:
    from http.server import ThreadingHTTPServer
except ImportError:
    from socketserver import ThreadingMixIn

    class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
        daemon_threads = True


ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(ROOT, "server_config.json")
LABELS = [
    ("kind", "申请类型"),
    ("name", "联系人"),
    ("title", "职务"),
    ("phone", "联系电话"),
    ("email", "工作邮箱"),
    ("org", "单位名称"),
    ("type", "实验室类型"),
    ("current", "目前管理方式"),
    ("volume", "样品规模"),
    ("priority", "最想先解决的事"),
    ("pilot", "试点科室"),
    ("need", "补充说明"),
]


def load_config():
    if not os.path.exists(CONFIG_PATH):
        raise FileNotFoundError(
            "缺少 server_config.json，请复制 server_config.example.json 后填写 QQ 授权码"
        )
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    if not cfg.get("smtp_pass") or "授权码" in str(cfg.get("smtp_pass")):
        raise ValueError("请在 server_config.json 中填写 QQ 邮箱 SMTP 授权码")
    return cfg


def china_now():
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")


def build_body(data):
    lines = []
    for key, label in LABELS:
        lines.append("%s：%s" % (label, data.get(key) or "（未填）"))
    lines.append("提交时间：%s" % china_now())
    plain = "\n".join(lines)

    rows = []
    for key, label in LABELS:
        value = data.get(key) or "（未填）"
        rows.append(
            "<tr>"
            "<td style='padding:8px 12px;border:1px solid #d7dee6;background:#f4f6f8;width:140px;'>%s</td>"
            "<td style='padding:8px 12px;border:1px solid #d7dee6;'>%s</td>"
            "</tr>" % (label, value)
        )
    rows.append(
        "<tr>"
        "<td style='padding:8px 12px;border:1px solid #d7dee6;background:#f4f6f8;'>提交时间</td>"
        "<td style='padding:8px 12px;border:1px solid #d7dee6;'>%s</td>"
        "</tr>" % china_now()
    )
    html = (
        "<div style=\"font-family:Arial,'Microsoft YaHei',sans-serif;font-size:14px;color:#1c2430;\">"
        "<p style=\"margin:0 0 12px;\">收到一条<strong>衡准 LIMS 共建试点</strong>申请：</p>"
        "<table style=\"border-collapse:collapse;width:100%%;max-width:640px;\">%s</table>"
        "</div>"
    ) % "".join(rows)
    return plain, html


def send_mail(cfg, data):
    org = data.get("org") or ""
    name = data.get("name") or ""
    subject = "【衡准LIMS共建申请】%s - %s" % (org, name)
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
    server = smtplib.SMTP_SSL(cfg["smtp_host"], int(cfg["smtp_port"]), context=context)
    try:
        server.login(cfg["smtp_user"], cfg["smtp_pass"])
        server.sendmail(cfg["smtp_user"], [cfg["mail_to"]], msg.as_string())
    finally:
        server.quit()


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        # 始终从项目根目录提供静态文件（兼容无 directory= 的旧 Python）
        path = urlparse(path).path
        path = path.split("?", 1)[0]
        path = path.split("#", 1)[0]
        if path.endswith("/"):
            path = path + "index.html"
        rel = path.lstrip("/")
        if not rel:
            rel = "index.html"
        full = os.path.normpath(os.path.join(ROOT, rel))
        if not full.startswith(ROOT):
            return os.path.join(ROOT, "index.html")
        return full

    def _json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.end_headers()
        if code != 204:
            self.wfile.write(body)

    def do_OPTIONS(self):
        if urlparse(self.path).path == "/api/apply":
            self._json(204, {})
            return
        self.send_error(404)

    def do_POST(self):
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
        except Exception as exc:
            self._json(500, {"ok": False, "error": str(exc)})

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))


def main():
    cfg = load_config()
    host = cfg.get("host", "0.0.0.0")
    port = int(cfg.get("port", 8080))
    server = ThreadingHTTPServer((host, port), Handler)
    print("衡准门户已启动：http://%s:%s" % (host, port))
    print("接口：POST /api/apply （QQ SMTP 发信）")
    print("Python：%s" % os.sys.version.split()[0])
    server.serve_forever()


if __name__ == "__main__":
    main()
