from socketserver import ThreadingTCPServer, StreamRequestHandler
from pathlib import Path
class Capture(StreamRequestHandler):
    def handle(self):
        def say(line): self.wfile.write((line+"\r\n").encode())
        say("220 localhost ESMTP test")
        rcpts=[]
        for raw in self.rfile:
            line=raw.decode(errors="replace").strip().upper()
            if line.startswith("EHLO "):
                say("250-localhost")
                say("250-AUTH PLAIN")
                say("250 8BITMIME")
            elif line.startswith("AUTH PLAIN"):
                if line=="AUTH PLAIN":
                    say("334 ")
                    self.rfile.readline()
                say("235 2.7.0 Test")
            elif line.startswith("RCPT TO:"):
                if "@EXAMPLE.TEST>" not in line:
                    say("550 only test addresses")
                else:
                    rcpts.append(line)
                    say("250 OK")
            elif line=="DATA":
                say("354 Go")
                data=[]
                for b in self.rfile:
                    if b==b'.\r\n':break
                    data.append(b)
                Path("/tmp/fixture-message").write_bytes(b"".join(data))
                Path("/tmp/fixture-envelope").write_text("\n".join(rcpts))
                say("250 OK")
            elif line=="QUIT":
                say("221 Bye")
                return
            else:
                say("250 OK")
with ThreadingTCPServer(("127.0.0.1",1025),Capture) as server:
    server.serve_forever()
