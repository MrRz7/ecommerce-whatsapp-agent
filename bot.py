"""Neonize WhatsApp gateway. Run from the project root."""
import argparse
import json
import logging
import os
import re
import time
from collections import deque
from pathlib import Path
from threading import Lock

from neonize.client import NewClient
from neonize.events import ConnectedEv, MessageEv
from agent import reply


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="Answer only private messages starting with #demo")
    parser.add_argument("--pairing-page", type=int, metavar="PORT", help="Also show pairing QR in a local browser")
    parser.add_argument("--session-db", type=Path, default=Path(__file__).with_name("whatsapp.sqlite3"),
                        help="Use a separate local WhatsApp session for a fresh pairing demonstration")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    client = NewClient(str(args.session_db))
    seen = deque(maxlen=2048)
    lock = Lock()

    if args.pairing_page:
        import io
        import segno
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        from html import escape
        from urllib.parse import parse_qs
        pairing = {"svg": b"", "connected": False, "updated": 0, "code": ""}

        @client.qr
        def show_qr(_, data: bytes):
            stream = io.BytesIO()
            segno.make_qr(data).save(stream, kind="svg", scale=5)
            pairing["svg"] = stream.getvalue()
            pairing["updated"] = time.monotonic()
            print("Pairing QR ready in the local browser.", flush=True)

        class PairingPage(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.path != "/pair" or self.headers.get("Origin") != f"http://127.0.0.1:{args.pairing_page}":
                    self.send_error(403)
                    return
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 100:
                    self.send_error(400)
                    return
                phone = parse_qs(self.rfile.read(length).decode()).get("phone", [""])[0].lstrip("+")
                if not re.fullmatch(r"[1-9][0-9]{6,14}", phone):
                    self.send_error(400, "Enter an international number without spaces")
                    return
                try:
                    pairing["code"] = client.PairPhone(phone, True)
                except Exception:
                    pairing["code"] = "تعذر إصدار كود. أعد تشغيل البوت وحاول فور ظهور رمز جديد."
                self.send_response(303)
                self.send_header("Location", "/")
                self.end_headers()

            def do_GET(self):
                if self.path != "/":
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                title = "تم ربط واتساب" if pairing["connected"] else "ربط حساب واتساب التجريبي"
                caption = "ابعت رسالة تبدأ بـ #demo من الرقم التاني." if args.demo and pairing["connected"] else (
                    "الأجهزة المرتبطة ← ربط جهاز" if not pairing["connected"] else "الحساب متصل بالمتجر")
                refresh = "<meta http-equiv=refresh content=5>" if not pairing["connected"] else ""
                signup = "" if pairing["connected"] else f"""<section><h3>الربط برقم الهاتف</h3>
                    <p>اكتب رقم حساب التجربة بمفتاح البلد، وبعدها أدخل الكود في واتساب على موبايلك.</p>
                    <form action="/pair" method="post"><input dir=ltr name=phone type=tel required
                    placeholder="+20…">
                    <button>إظهار كود الربط</button></form><p dir=ltr>{escape(pairing['code'])}</p></section>"""
                qr = pairing["svg"] if time.monotonic() - pairing["updated"] < 60 else b""
                self.wfile.write(f"""<!doctype html><meta charset=utf-8><title>CodeMZ · WhatsApp</title>
                    <body dir=rtl style="font:22px Tahoma;text-align:center;background:#f4f6f4;color:#15382d;padding:3vh">
                    <h1>{title}</h1><p>{caption}</p>""".encode() + qr + signup.encode())
                if refresh:
                    self.wfile.write(b"<script>setInterval(()=>{if(!['INPUT','BUTTON'].includes(document.activeElement.tagName))location.reload()},5000)</script>")

            def log_message(self, *unused):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", args.pairing_page), PairingPage)
        Thread(target=server.serve_forever, daemon=True).start()

    def record(kind: str, value: str):
        evidence = os.getenv("CODEMZ_DEMO_LOG")
        if args.demo and evidence:
            with open(evidence, "a", encoding="utf-8") as stream:
                print(json.dumps({"event": kind, "text": value}, ensure_ascii=False), file=stream)

    @client.event(ConnectedEv)
    def connected(_, __):
        if args.pairing_page:
            pairing.update(svg=b"", connected=True)
        print("WhatsApp connected", flush=True)
        record("connected", "WhatsApp connected")

    @client.event(MessageEv)
    def incoming(bot, event):
        source = event.Info.MessageSource
        if source.IsFromMe or source.IsGroup or source.Chat.Server not in {"s.whatsapp.net", "lid"}:
            return
        text = event.Message.conversation or event.Message.extendedTextMessage.text
        if not text.strip() or (args.demo and not text.strip().lower().startswith("#demo ")):
            return
        phone_jid = next((jid for jid in (source.Sender, source.SenderAlt)
                          if jid.Server == "s.whatsapp.net" and jid.User), source.Chat)
        phone = f"{phone_jid.User}@{phone_jid.Server}"
        key = (phone, event.Info.ID)
        with lock:
            if key in seen:
                return
            seen.append(key)
        message = text.strip()[6:].strip() if args.demo else text.strip()
        record("customer", message)
        answer = reply(phone, message)
        bot.send_message(source.Chat, answer)
        record("reply", answer)

    client.connect()


if __name__ == "__main__":
    main()
