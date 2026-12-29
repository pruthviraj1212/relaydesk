import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from retrieval import suggest

ROOT = Path(__file__).parent
SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets(
 id INTEGER PRIMARY KEY, name TEXT, subject TEXT, body TEXT, status TEXT DEFAULT 'Open',
 owner TEXT DEFAULT 'Unassigned', version INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS articles(id INTEGER PRIMARY KEY, title TEXT UNIQUE, body TEXT);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ticket INTEGER REFERENCES tickets,
 action TEXT, note TEXT, stamp TEXT DEFAULT CURRENT_TIMESTAMP);
"""
ARTICLES = [
 ('Billing · Duplicate charge', 'If you see a duplicate charge after a plan upgrade, check whether both payments have settled. If they have, share the two invoice numbers so we can review the extra payment. Please leave out card details.'),
 ('Access · Reset password', 'Use the reset password link on the login page. The email link expires after 30 minutes. Request a fresh link if the first one expired.'),
 ('Workspace · Invite members', 'To invite team members, open Workspace settings, select Members and choose Invite. Only an admin can add a new member.'),
 ('Billing · Export invoices', 'To export invoices as PDF files, open Billing history and select Download on each invoice. Only billing admins have access.'),
 ('Data · CSV export', 'Open Reports, choose your date range and select Export CSV. Large reports arrive by email within one hour.'),
 ('Plans · Cancel subscription', 'To cancel a subscription, open Plan settings and choose Cancel renewal. Access continues until the end of the paid period.')]
SAMPLES = [
 ('Maya Chen','Duplicate charge after upgrade','Hi there, we upgraded our team to Pro yesterday and now I see two payments on our statement. Could you check the duplicate charge and let me know what you need from me?'),
 ('Arjun Patel','Reset password link expired','The login email arrived late. Can I request a new link?'),
 ('Leah Carter','Invite team members','Where can an admin add a member?'),
 ('Sam Rivera','Export invoices as PDF','Can I download last month’s invoice from billing history?'),
 ('Noah Kim','Enterprise procurement','Do you support contracts in Japanese?'),
 ('Aisha Ali','CSV export missing','Where do large reports arrive?'),
 ('Leo Park','Cancel subscription','Will we lose access before renewal?')]

def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    with db:
        if not db.execute('select count(*) from tickets').fetchone()[0]:
            db.executemany('insert into tickets(name,subject,body) values(?,?,?)', SAMPLES)
            db.executemany('insert into articles(title,body) values(?,?)', ARTICLES)
    return db

def state(db):
    articles = list(map(dict, db.execute('select * from articles')))
    tickets = list(map(dict, db.execute('select * from tickets order by id desc')))
    for t in tickets:
        t.update(suggest(t, articles))
        t['events'] = list(map(dict, db.execute('select * from events where ticket=? order by id', (t['id'],))))
    return dict(tickets=tickets, articles=articles)

def change(db, data):
    def field(k, limit=3000):
        v = data.get(k)
        if not isinstance(v, str) or not 0 < len(v.strip()) <= limit:
            raise ValueError('Invalid '+k)
        return v.strip()

    action = field('action')
    with db:
        if action == 'ticket':
            db.execute('insert into tickets(name,subject,body) values(?,?,?)',
                       (field('name',60),field('subject',120),field('body')))
            return
        if action == 'article':
            db.execute('insert into articles(title,body) values(?,?)',(field('title',100),field('body',1800)))
            return
        if type(data.get('id')) is not int:
            raise ValueError('Choose a ticket')
        row = db.execute('select * from tickets where id=?',(data['id'],)).fetchone()
        if not row or row['version'] != data.get('version'):
            raise ValueError('Ticket changed. Refresh before continuing.')
        status, owner = row['status'], row['owner']
        note = ''
        if action == 'Reopen' and status == 'Resolved':
            status = 'Open'
        elif status == 'Resolved':
            raise ValueError('Reopen first')
        elif action == 'Resolve':
            note, status = field('note'), 'Resolved'
        elif action == 'Escalate':
            note, status, owner = field('note'), 'Escalated', 'Specialist'
        elif action == 'Note':
            note = field('note')
        elif action == 'Assign':
            owner = note = field('owner',40)
        else:
            raise ValueError('Unknown action')
        db.execute('update tickets set status=?,owner=?,version=version+1 where id=?',
                   (status,owner,row['id']))
        db.execute('insert into events(ticket,action,note) values(?,?,?)',(row['id'],action,note))

class Handler(BaseHTTPRequestHandler):
    def reply(self, value, code=200, mime='application/json'):
        payload = value if isinstance(value,bytes) else json.dumps(value).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == '/':
            return self.reply((ROOT/'index.html').read_bytes(),200,'text/html')
        if self.path == '/api':
            return self.reply(state(self.server.db))
        self.reply({},404)

    def do_POST(self):
        try:
            size = int(self.headers.get('Content-Length',0))
            if self.path != '/api' or self.headers.get('Content-Type') != 'application/json' or not 0<size<=24000:
                raise ValueError('Invalid request')
            data = json.loads(self.rfile.read(size))
            if not isinstance(data,dict):
                raise ValueError('Object required')
            change(self.server.db,data)
            self.reply(state(self.server.db))
        except (ValueError,sqlite3.IntegrityError) as error:
            self.reply(dict(error=str(error)),400)

if __name__ == '__main__':
    server = HTTPServer(('127.0.0.1',int(os.getenv('PORT',8101))),Handler)
    server.db = connect(os.getenv('DB','relay.db'))
    server.serve_forever()
