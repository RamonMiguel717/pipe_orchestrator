"""Servidor SMTP local, só para testes e demonstração: aceita qualquer mensagem e mostra/guarda o texto.

Uso na demonstração (deixe rodando num terminal):

    python scripts/smtp_local.py --port 2525

e no config.toml do pipeorc:

    [alerts.smtp]
    host = "127.0.0.1"
    port = 2525
    tls = "none"
    sender = "pipeorc@localhost"

Não autentica, não cifra e não entrega a ninguém. Só biblioteca padrão.
"""

from __future__ import annotations

import argparse
import email
import email.policy
import socketserver
import threading
from dataclasses import dataclass, field
from email.message import EmailMessage


@dataclass
class Received:
    sender: str
    recipients: list[str]
    message: EmailMessage


@dataclass
class Inbox:
    messages: list[Received] = field(default_factory=list)
    event: threading.Event = field(default_factory=threading.Event)

    def add(self, item: Received) -> None:
        self.messages.append(item)
        self.event.set()


class _Handler(socketserver.StreamRequestHandler):
    server: _Server

    def _send(self, line: str) -> None:
        self.wfile.write((line + "\r\n").encode("ascii"))

    def handle(self) -> None:
        self._send("220 smtp-local pronto")
        sender, recipients = "", []
        while True:
            raw = self.rfile.readline()
            if not raw:
                return
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            cmd = line[:4].upper()
            if cmd in ("EHLO", "HELO"):
                self._send("250 smtp-local")
            elif cmd == "MAIL":
                sender, recipients = line.split(":", 1)[1].strip().strip("<>"), []
                self._send("250 ok")
            elif cmd == "RCPT":
                recipients.append(line.split(":", 1)[1].strip().strip("<>"))
                self._send("250 ok")
            elif cmd == "DATA":
                self._send("354 termine com <CRLF>.<CRLF>")
                chunks: list[bytes] = []
                while True:
                    part = self.rfile.readline()
                    if not part or part in (b".\r\n", b".\n"):
                        break
                    chunks.append(part[1:] if part.startswith(b"..") else part)
                msg = email.message_from_bytes(b"".join(chunks), policy=email.policy.default)
                self.server.inbox.add(Received(sender, list(recipients), msg))  # type: ignore[arg-type]
                if self.server.verbose:
                    print(f"--- e-mail para {', '.join(recipients)}: {msg['Subject']}")
                    body = msg.get_body(("plain",))
                    print(body.get_content() if body is not None else "")
                self._send("250 recebido")
            elif cmd == "QUIT":
                self._send("221 ate logo")  # respostas SMTP só em ASCII
                return
            else:  # RSET, NOOP e o resto
                self._send("250 ok")


class _Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, port: int, verbose: bool):
        super().__init__(("127.0.0.1", port), _Handler)
        self.inbox = Inbox()
        self.verbose = verbose


class FakeSMTPServer:
    """Em segundo plano, numa porta livre (port=0) ou fixa. `inbox.messages` guarda o que chegou."""

    def __init__(self, port: int = 0, verbose: bool = False):
        self._server = _Server(port, verbose)
        self.port = self._server.server_address[1]
        self.inbox = self._server.inbox
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True, name="smtp-local")

    def __enter__(self) -> FakeSMTPServer:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=2525)
    args = parser.parse_args()
    server = _Server(args.port, verbose=True)
    print(f"SMTP local em 127.0.0.1:{args.port} (Ctrl+C para sair)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
