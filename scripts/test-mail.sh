#!/usr/bin/env bash
# Synthetic mail only, bound to loopback in an isolated CI job.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
sudo apt-get -qq update > /tmp/apt.log 2>&1 || true
sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends dovecot-imapd >/tmp/dovecot-install.log
sudo systemctl stop dovecot || true
dir=/tmp/mailtest
mkdir -p "$dir"/{data,run,state}
mkdir -p "$dir"/data/Maildir/{cur,tmp,new}
for folder in Drafts Sent Junk Trash Archive; do mkdir -p "$dir/data/Maildir/.$folder"/{cur,tmp,new}; done
python3 - <<'PY'
from email.message import EmailMessage
from email.utils import formatdate
from pathlib import Path
import time,os
def pdf():
    pieces = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>',
    ]
    for page in [5,6]:
        pieces.append(b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 360 480] /Resources << /Font << /F1 7 0 R >> >> /Contents %d 0 R >>'%page)
    for n in (1,2):
        stream=b'0.04 0.39 0.89 rg 20 335 320 110 re f 1 1 1 rg BT /F1 22 Tf 42 384 Td (ANTLOOK / %d) Tj ET 0 0 0 rg BT /F1 14 Tf 28 264 Td (Programma della giornata) Tj ET'%n
        pieces.append(b'<< /Length %d >>\nstream\n'%len(stream)+stream+b'\nendstream')
    pieces.append(b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>')
    file=b'%PDF-1.4\n'
    offsets=[]
    for n,body in enumerate(pieces,1):
        offsets.append(len(file))
        file+=b'%d 0 obj\n'%n+body+b'\nendobj\n'
    start=len(file)
    file+=b'xref\n0 8\n0000000000 65535 f \n'+b''.join(b'%010d 00000 n \n'%i for i in offsets)
    return file+b'trailer\n<< /Size 8 /Root 1 0 R >>\nstartxref\n%d\n'%start+b'%%EOF\n'
for i in range(25):
    m=EmailMessage()
    m["From"]=("Anna Rossi" if i%2 else "Luca Neri")+" <mittente@example.test>"
    brands={2:"Netflix <test@members.netflix.com>",5:"LinkedIn <test@linkedin.com>",6:"Spotify <test@spotify.com>",7:"Zalando <test@news.zalando.it>",3:"Samsung <test@m1.email.samsung.com>",4:"NBA <test@email.nba.com>"}
    if i in brands:m.replace_header("From",brands[i])
    m["To"]="prova@example.test"
    m["Subject"]="Programma numero %02d"%i
    m["Date"]=formatdate(time.time()-60*i)
    if i==0 and os.getenv('SUITE')=='organize':m['List-Unsubscribe']='<https://newsletter.example.test/leave>'
    m["Message-ID"]="<mail%d@example.test>"%i
    m.set_content("Incontro sabato ═══════════════ ( ? lid=example&cid=sport:news:mail ) ( ?lid=two&cid=sport ) alle 10" if i==4 else "Ciao Ada, ci vediamo sabato alle 10? Ti mando il programma della giornata. A presto!")
    if i==0:
        m.set_content("Hello, your new schedule is available. Please check your account for the details of the meeting.")
        m.add_alternative("<h2>Programma della giornata</h2><p>We have received your request. Please check your account for the new message.</p>"+"<p>You can now review the schedule for your next meeting with the team.</p>"*16,subtype='html')
    else:m.add_alternative("<h2>Programma della giornata</h2><p>Ciao Ada, ci vediamo sabato alle 10?</p>"+"<p>Appuntamento con il gruppo in centro.</p>"*16,subtype='html')
    if i==0 and os.getenv('SUITE')=='pdf':
        Path('/tmp/antlook-programma.pdf').write_bytes(pdf())
        m.add_attachment(pdf(),maintype='application',subtype='pdf',filename='programma.pdf')
    p=Path('/tmp/mailtest/data/Maildir/cur')/(str(1700000100-i)+'.test:2,'+('S' if i%2 else ''))
    p.write_bytes(m.as_bytes())
    # Internal delivery timestamp differs from the displayed Date header.
    timestamp=time.time()+30 if i==3 else time.time()-60*i
    os.utime(p,(timestamp,timestamp))
PY
sudo chown -R nobody:nogroup "$dir/data"
cat > "$dir/config" <<'CONF'
base_dir = /tmp/mailtest/run
state_dir = /tmp/mailtest/state
log_path = /tmp/mailtest/server.log
listen = 127.0.0.1
protocols = imap
ssl = no
disable_plaintext_auth = no
mail_location = maildir:~/Maildir
mail_privileged_group =
passdb {
 driver = static
 args = password=fixture
}
userdb {
 driver = static
 args = uid=nobody gid=nogroup home=/tmp/mailtest/data
}
service imap-login {
 inet_listener imap {
  port = 1143
 }
}
namespace inbox {
 inbox = yes
 separator = /
 mailbox Drafts {
  special_use = \Drafts
 }
 mailbox Sent {
  special_use = \Sent
 }
 mailbox Junk {
  special_use = \Junk
 }
 mailbox Trash {
  special_use = \Trash
 }
 mailbox Archive {
  special_use = \Archive
 }
}
CONF
sudo dovecot -c "$dir/config"
python3 - <<'PY'
import imaplib
with imaplib.IMAP4('127.0.0.1',1143) as c:
    c.login("prova@example.test","fixture")
    assert c.select()[1] == [b'25']
PY
python3 scripts/sink.py >/tmp/smtp.log 2>&1 &
