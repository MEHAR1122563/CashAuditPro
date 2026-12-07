import os, sqlite3, csv, io
from datetime import datetime, date
from functools import wraps
from flask import Flask, request, redirect, url_for, session, flash, render_template_string, send_file
from werkzeug.security import generate_password_hash, check_password_hash

app=Flask(__name__)
app.secret_key=os.environ.get("SECRET_KEY","replace-this-secret-before-deployment")
DB=os.environ.get("CASHAUDIT_DB","cashaudit.db")
CHECKS=[
("Bank confirmations","Send confirmations under auditor control; investigate non-replies."),
("Bank statements and agreements","Inspect statements, account ownership, restrictions and terms."),
("Physical cash count","Count cash on hand and reconcile to accounting records."),
("Reperform bank reconciliations","Recalculate reconciling items and investigate old items."),
("Deposits in transit","Trace to subsequent bank credits and test cutoff."),
("Outstanding cheques","Trace to subsequent bank debits and investigate stale items."),
("Interbank transfers / kiting","Compare book and bank dates on both sides of transfers."),
("Receipts and payments cutoff","Test transactions immediately before and after year-end."),
("Omitted accounts and liabilities","Review bank correspondence, fees, interest and overdraft arrangements."),
("Cash equivalents","Assess liquidity, known cash amount, value risk, purpose and maturity from acquisition."),
("Presentation and disclosure","Review restricted balances, overdrafts and classification."),
("Unusual and duplicate transactions","Investigate duplicate amounts, unusual transfers and unsupported entries.")
]
def conn():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init():
 with conn() as c:
  c.executescript("""
  CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE,password TEXT,role TEXT);
  CREATE TABLE IF NOT EXISTS companies(id INTEGER PRIMARY KEY,name TEXT,currency TEXT,year_end TEXT);
  CREATE TABLE IF NOT EXISTS tx(id INTEGER PRIMARY KEY,company INTEGER,source TEXT,txdate TEXT,description TEXT,reference TEXT,amount REAL,status TEXT DEFAULT 'Unmatched');
  CREATE TABLE IF NOT EXISTS recon(company INTEGER PRIMARY KEY,bank REAL DEFAULT 0,dit REAL DEFAULT 0,cheques REAL DEFAULT 0,book REAL DEFAULT 0,interest REAL DEFAULT 0,charges REAL DEFAULT 0);
  CREATE TABLE IF NOT EXISTS tasks(company INTEGER,idx INTEGER,done INTEGER DEFAULT 0,PRIMARY KEY(company,idx));
  """)
  if not c.execute("select count(*) from users").fetchone()[0]:
   c.execute("insert into users(username,password,role) values(?,?,?)",("admin",generate_password_hash("ChangeMe123!"),"admin"))
def login_req(f):
 @wraps(f)
 def w(*a,**k):
  if not session.get("uid"): return redirect(url_for("login"))
  return f(*a,**k)
 return w
def company():
 if not session.get("company"): return None
 with conn() as c: return c.execute("select * from companies where id=?",(session["company"],)).fetchone()
def page(body, title="CashAudit Pro"):
 shell="""<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{{title}}</title>
 <style>
 *{box-sizing:border-box}body{margin:0;background:#f2f5fa;color:#19283c;font:14px system-ui,Arial}.side{background:#14253e;color:white;padding:16px;display:flex;gap:15px;align-items:center;flex-wrap:wrap}.side b{font-size:20px}.side a{color:#e4ebf5;text-decoration:none;padding:7px}.wrap{max-width:1200px;margin:auto;padding:22px}.panel,.metric{background:white;border:1px solid #e1e7ef;border-radius:12px;padding:17px;margin:12px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}.metric small{color:#69788d}.metric strong{display:block;font-size:25px;margin-top:6px}h1{margin:8px 0}p{color:#627188}.btn,button{display:inline-block;background:#315fce;color:white;border:0;border-radius:8px;padding:10px 14px;cursor:pointer;text-decoration:none;font-weight:650}input,select{padding:9px;border:1px solid #dce3ed;border-radius:8px;max-width:100%;margin:4px 0 12px}label{display:block;color:#65748a;font-size:12px;font-weight:700}table{width:100%;border-collapse:collapse;font-size:12px}td,th{padding:9px;border-bottom:1px solid #edf0f4;text-align:left}th{color:#66758b}.scroll{overflow:auto}.flash{background:#e8f1ff;padding:10px;border-radius:8px;margin:8px 0}.bad{color:#b52e42}.ok{color:#12845b}.muted{color:#69788d;font-size:12px}.row{display:flex;gap:15px;flex-wrap:wrap}.row>div{flex:1;min-width:180px}.check{padding:10px;border:1px solid #e3e8ef;border-radius:8px;margin:7px 0}.notice{background:#eef4ff;padding:11px;border-radius:8px;color:#31528d}.login{max-width:400px;margin:10vh auto}.right{float:right}@media(max-width:650px){.wrap{padding:12px}.side{gap:6px}.side a{font-size:12px;padding:5px}}
 @media print{.side,.noprint{display:none}.wrap{padding:0}}
 </style></head><body>{% if session.get('uid') %}<nav class=side><b>◈ CashAudit Pro</b><a href='/'>Dashboard</a><a href='/companies'>Companies</a><a href='/transactions'>Transactions</a><a href='/reconciliation'>Reconciliation</a><a href='/audit'>Audit checklist</a><a href='/equivalents'>Cash equivalents</a><a href='/report'>Reports</a><a href='/users'>Users</a><a href='/password'>Password</a><a href='/logout'>Logout</a></nav>{% endif %}<main class=wrap>{% for cat,msg in get_flashed_messages(with_categories=true) %}<div class=flash>{{msg}}</div>{% endfor %}"""+body+"""</main></body></html>"""
 return render_template_string(shell,title=title,company=company(),checks=CHECKS,**{})

@app.route("/login",methods=["GET","POST"])
def login():
 if request.method=="POST":
  with conn() as c: u=c.execute("select * from users where username=?",(request.form["username"],)).fetchone()
  if u and check_password_hash(u["password"],request.form["password"]):
   session.clear();session["uid"]=u["id"];session["username"]=u["username"];session["role"]=u["role"];return redirect("/")
  flash("Username or password incorrect.")
 return page("""<div class=panel login><h1>CashAudit Pro</h1><p>Secure audit workspace login</p><form method=post><label>Username</label><input name=username required><label>Password</label><input type=password name=password required><button>Sign in</button></form><p class=muted>Initial login: admin / ChangeMe123! — change it immediately.</p></div>""","Login")
@app.route("/logout")
def logout(): session.clear();return redirect("/login")
@app.route("/")
@login_req
def home():
 co=company()
 if not co:return redirect("/companies")
 with conn() as c:
  nbank=c.execute("select count(*) from tx where company=? and source='Bank'",(co["id"],)).fetchone()[0]
  nbook=c.execute("select count(*) from tx where company=? and source='Book'",(co["id"],)).fetchone()[0]
  matched=c.execute("select count(*) from tx where company=? and status='Matched'",(co["id"],)).fetchone()[0]
  unmatched=c.execute("select count(*) from tx where company=? and status='Unmatched'",(co["id"],)).fetchone()[0]
  r=c.execute("select * from recon where company=?",(co["id"],)).fetchone()
  tasks=c.execute("select count(*) from tasks where company=? and done=1",(co["id"],)).fetchone()[0]
 ab=r["bank"]+r["dit"]-r["cheques"];ak=r["book"]+r["interest"]-r["charges"]
 return page(f"""<h1>Audit dashboard</h1><p>{co['name']} · {co['currency']} · Cash and cash equivalents</p><div class=grid><div class=metric><small>Bank transactions</small><strong>{nbank}</strong></div><div class=metric><small>Ledger transactions</small><strong>{nbook}</strong></div><div class=metric><small>Matched items</small><strong>{matched}</strong></div><div class=metric><small>Open exceptions</small><strong>{unmatched}</strong></div></div><div class=grid><div class=panel><h3>Reconciliation status</h3><p>Adjusted bank: <b>{co['currency']} {ab:,.2f}</b></p><p>Adjusted book: <b>{co['currency']} {ak:,.2f}</b></p><b class={'ok' if abs(ab-ak)<.01 else 'bad'}>{'Balanced' if abs(ab-ak)<.01 else 'Out of balance'} · Difference {ab-ak:,.2f}</b><p><a href=/reconciliation>Open reconciliation →</a></p></div><div class=panel><h3>Audit progress</h3><strong>{tasks} / {len(CHECKS)} procedures completed</strong><p><a href=/audit>Open audit checklist →</a></p><p><a href=/report>Generate working paper report →</a></p></div></div><div class=notice>Audit matching is a review aid only. Verify matches with bank evidence and supporting documents.</div>""")
@app.route("/companies",methods=["GET","POST"])
@login_req
def companies():
 if request.method=="POST":
  name=request.form["name"].strip()
  if name:
   with conn() as c:
    cur=c.execute("insert into companies(name,currency,year_end) values(?,?,?)",(name,request.form.get("currency","PKR"),request.form.get("year_end","")))
    cid=cur.lastrowid;c.execute("insert into recon(company) values(?)",(cid,))
    c.executemany("insert into tasks(company,idx) values(?,?)",[(cid,i) for i in range(len(CHECKS))])
   session["company"]=cid;return redirect("/")
 with conn() as c: rows=c.execute("select * from companies order by name").fetchall()
 return page("""<h1>Companies</h1><div class=panel><h3>Create company workspace</h3><form method=post><div class=row><div><label>Company name</label><input name=name required></div><div><label>Currency</label><select name=currency><option>PKR</option><option>USD</option><option>EUR</option><option>GBP</option></select></div><div><label>Financial year end</label><input type=date name=year_end></div></div><button>Create company</button></form></div><div class=panel><h3>Existing companies</h3>{% for x in rows %}<p><a href='/switch/{{x.id}}'>{{x.name}} ({{x.currency}})</a></p>{% else %}<p>No company yet.</p>{% endfor %}</div>""").replace("</main>","") if False else render_template_string(page_shell_companies(),rows=rows)
def page_shell_companies():
 return """<!doctype html><html><head><meta name=viewport content='width=device-width,initial-scale=1'><title>Companies</title><style>body{font:14px system-ui;background:#f3f6fb;color:#1b2a40;margin:0}.side{background:#14253e;padding:16px}.side a{color:white;margin:8px}.wrap{max-width:1000px;margin:auto;padding:20px}.panel{background:white;padding:18px;border-radius:12px;margin:12px 0}input,select{padding:9px;margin:5px}button{background:#315fce;color:white;padding:10px;border:0;border-radius:7px}</style></head><body><nav class=side><a href='/'>Dashboard</a><a href='/companies'>Companies</a><a href='/transactions'>Transactions</a><a href='/reconciliation'>Reconciliation</a><a href='/audit'>Audit</a><a href='/equivalents'>Cash equivalents</a><a href='/report'>Reports</a><a href='/logout'>Logout</a></nav><main class=wrap>{% for cat,msg in get_flashed_messages(with_categories=true) %}<p>{{msg}}</p>{% endfor %}<h1>Companies</h1><div class=panel><h3>Create company workspace</h3><form method=post><label>Company name</label><input name=name required><label>Currency</label><select name=currency><option>PKR</option><option>USD</option><option>EUR</option><option>GBP</option></select><label>Financial year end</label><input type=date name=year_end><button>Create company</button></form></div><div class=panel><h3>Existing companies</h3>{% for x in rows %}<p><a href='/switch/{{x.id}}'>{{x.name}} ({{x.currency}})</a></p>{% else %}<p>No company yet.</p>{% endfor %}</div></main></body></html>"""
@app.route("/switch/<int:cid>")
@login_req
def switch(cid):
 with conn() as c: ok=c.execute("select id from companies where id=?",(cid,)).fetchone()
 if not ok:return redirect("/companies")
 session["company"]=cid;return redirect("/")
def parse_csv(file,src):
 text=file.stream.read().decode("utf-8-sig",errors="replace");reader=csv.DictReader(io.StringIO(text));out=[]
 if not reader.fieldnames:raise ValueError("CSV header row missing")
 for row in reader:
  d={str(k or "").strip().lower().replace(" ","_"):v for k,v in row.items()}
  def m(v):
   try:return float(str(v or 0).replace(",","").replace("₨",""))
   except:return 0.0
  amount=m(d.get("amount")) if d.get("amount") not in (None,"") else m(d.get("credit"))-m(d.get("debit"))
  dt=(d.get("date") or d.get("transaction_date") or "")[:10]
  desc=d.get("description") or d.get("narration") or d.get("details") or ""
  ref=d.get("reference") or d.get("ref") or ""
  if dt or desc or ref or amount:out.append((src,dt,desc,ref,amount))
 return out
def rematch(cid,dtol=3,atol=1):
 with conn() as c:
  bs=c.execute("select * from tx where company=? and source='Bank' order by id",(cid,)).fetchall()
  ks=c.execute("select * from tx where company=? and source='Book' order by id",(cid,)).fetchall();used=set()
  for b in bs:
   found=None
   for k in ks:
    if k["id"] in used:continue
    try:days=abs((date.fromisoformat(b["txdate"])-date.fromisoformat(k["txdate"])).days)
    except:days=999
    if abs(b["amount"]-k["amount"])<=atol and days<=dtol:found=k;break
   if found:used.add(found["id"]);c.execute("update tx set status='Matched' where id in (?,?)",(b["id"],found["id"]))
   else:c.execute("update tx set status='Unmatched' where id=?",(b["id"],))
  for k in ks:c.execute("update tx set status=? where id=?",("Matched" if k["id"] in used else "Unmatched",k["id"]))
@app.route("/transactions",methods=["GET","POST"])
@login_req
def transactions():
 co=company()
 if not co:return redirect("/companies")
 if request.method=="POST":
  src=request.form.get("source");f=request.files.get("file")
  if src not in ("Bank","Book") or not f:flash("Choose a valid CSV file.")
  else:
   try:
    rows=parse_csv(f,src)
    with conn() as c:c.executemany("insert into tx(company,source,txdate,description,reference,amount) values(?,?,?,?,?,?)",[(co["id"],*r) for r in rows])
    rematch(co["id"]);flash(f"Imported {len(rows)} {src} records.")
   except Exception as e:flash("CSV import error: "+str(e))
  return redirect("/transactions")
 with conn() as c:rows=c.execute("select * from tx where company=? order by id desc",(co["id"],)).fetchall()
 body="""<h1>Transactions & automatic matching</h1><div class=panel><h3>Upload CSV</h3><form method=post enctype=multipart/form-data><label>Source</label><select name=source><option>Bank</option><option>Book</option></select><label>CSV file</label><input type=file name=file accept=.csv required><button>Import & match</button></form><p class=muted>CSV headers: date, description, reference, debit, credit. Alternatively use amount (receipts positive, payments negative). Excel files should be saved as CSV.</p></div><div class=panel><form method=post action=/rematch><label>Date tolerance (days)</label><input type=number name=days value=3 min=0 max=30><label>Amount tolerance</label><input type=number name=amount value=1 step=.01 min=0><button>Run matching again</button></form><p><a href=/export>Download CSV register</a></p><div class=scroll><table><tr><th>Date</th><th>Source</th><th>Description</th><th>Reference</th><th>Amount</th><th>Status</th></tr>{% for t in rows %}<tr><td>{{t.txdate}}</td><td>{{t.source}}</td><td>{{t.description}}</td><td>{{t.reference}}</td><td>{{'%.2f'|format(t.amount)}}</td><td>{{t.status}}</td></tr>{% else %}<tr><td colspan=6>No transactions imported.</td></tr>{% endfor %}</table></div></div>"""
 return render_template_string(page_shell_generic(body),rows=rows,company=co,session=session)
def page_shell_generic(body):
 return """<!doctype html><html><head><meta name=viewport content='width=device-width,initial-scale=1'><style>body{font:14px system-ui;background:#f3f6fb;color:#1b2a40;margin:0}.side{background:#14253e;padding:16px;display:flex;flex-wrap:wrap;gap:12px}.side a{color:white;text-decoration:none}.wrap{max-width:1100px;margin:auto;padding:20px}.panel{background:white;padding:18px;border-radius:12px;margin:12px 0}input,select{padding:9px;margin:5px;border:1px solid #ddd;border-radius:7px}button{background:#315fce;color:white;padding:10px 14px;border:0;border-radius:7px}.muted{color:#69788d;font-size:12px}table{border-collapse:collapse;width:100%;font-size:12px}td,th{text-align:left;padding:8px;border-bottom:1px solid #eee}.scroll{overflow:auto}</style></head><body><nav class=side><a href='/'>Dashboard</a><a href='/companies'>Companies</a><a href='/transactions'>Transactions</a><a href='/reconciliation'>Reconciliation</a><a href='/audit'>Audit</a><a href='/equivalents'>Cash equivalents</a><a href='/report'>Reports</a><a href='/users'>Users</a><a href='/password'>Password</a><a href='/logout'>Logout</a></nav><main class=wrap>{% for cat,msg in get_flashed_messages(with_categories=true) %}<p class=muted>{{msg}}</p>{% endfor %}<p><b>{{company.name}}</b></p>"""+body+"""</main></body></html>"""
@app.route("/rematch",methods=["POST"])
@login_req
def rematch_route():
 co=company()
 if co:rematch(co["id"],max(0,min(30,int(request.form.get("days",3)))),max(0,float(request.form.get("amount",1))))
 flash("Matching refreshed; inspect unmatched entries.");return redirect("/transactions")
@app.route("/reconciliation",methods=["GET","POST"])
@login_req
def reconciliation():
 co=company()
 if not co:return redirect("/companies")
 if request.method=="POST":
  vals=[float(request.form.get(k) or 0) for k in ("bank","dit","cheques","book","interest","charges")]
  with conn() as c:c.execute("update recon set bank=?,dit=?,cheques=?,book=?,interest=?,charges=? where company=?",(*vals,co["id"]))
  flash("Reconciliation saved.")
 with conn() as c:r=c.execute("select * from recon where company=?",(co["id"],)).fetchone()
 ab=r["bank"]+r["dit"]-r["cheques"];ak=r["book"]+r["interest"]-r["charges"]
 body="""<h1>Bank reconciliation</h1><div class=panel><form method=post><div class=row>{% for key,label in [('bank','Bank statement balance'),('dit','Deposits in transit (+)'),('cheques','Outstanding cheques (-)'),('book','Cash ledger balance'),('interest','Interest credit (+)'),('charges','Bank charges (-)')] %}<div><label>{{label}}</label><input type=number step=.01 name={{key}} value={{r[key]}}></div>{% endfor %}</div><button>Save & calculate</button></form></div><div class=panel><h3>Adjusted bank: {{co.currency}} {{'%.2f'|format(ab)}}</h3><h3>Adjusted book: {{co.currency}} {{'%.2f'|format(ak)}}</h3><b class={{'ok' if (ab-ak)|abs<0.01 else 'bad'}}>{{'Balanced' if (ab-ak)|abs<0.01 else 'Out of balance'}} — Difference {{'%.2f'|format(ab-ak)}}</b><p>Bank + deposits in transit − outstanding cheques. Books + interest − charges.</p></div>"""
 return render_template_string(page_shell_generic(body),r=r,ab=ab,ak=ak,co=co,company=co)
@app.route("/audit",methods=["GET","POST"])
@login_req
def audit():
 co=company()
 if not co:return redirect("/companies")
 if request.method=="POST":
  with conn() as c:
   for i in range(len(CHECKS)):c.execute("update tasks set done=? where company=? and idx=?",(int(request.form.get("t"+str(i))=="on"),co["id"],i))
  flash("Audit checklist saved.")
 with conn() as c:rows=c.execute("select * from tasks where company=? order by idx",(co["id"],)).fetchall()
 body="""<h1>Audit procedures & assertions</h1><form method=post><div class=panel>{% for i,item in enumerate(checks) %}<label class=check><input type=checkbox name='t{{i}}' {% if rows[i].done %}checked{% endif %}> <b>{{item[0]}}</b><br><span class=muted>{{item[1]}}</span></label>{% endfor %}<button>Save checklist</button></div></form><p class=muted>Completion marks are workflow tracking only; retain supporting evidence and document findings.</p>"""
 return render_template_string(page_shell_generic(body),rows=rows,checks=CHECKS,enumerate=enumerate,co=co,company=co)
@app.route("/equivalents",methods=["GET","POST"])
@login_req
def equivalents():
 result=None
 if request.method=="POST":
  try:
   a=date.fromisoformat(request.form["acq"]);m=date.fromisoformat(request.form["mat"]);days=(m-a).days
   result=(days,0<=days<=92 and request.form.get("purpose")=="short")
  except:flash("Please enter valid dates.")
 body="""<h1>Cash equivalents screening</h1><div class=panel><form method=post><label>Investment description</label><input name=name><div class=row><div><label>Acquisition date</label><input type=date name=acq required></div><div><label>Maturity date</label><input type=date name=mat required></div></div><label>Purpose when acquired</label><select name=purpose><option value=short>Meet short-term cash commitments</option><option value=other>Investment / yield generation</option></select><button>Assess</button></form>{% if result %}<p><b>{{result[0]}} days from acquisition.</b> <span class={{'ok' if result[1] else 'bad'}}>{{'Potentially meets time/purpose screen' if result[1] else 'Screen not met'}}</span></p><p>Also assess high liquidity, conversion to known cash amount and insignificant value risk. Preliminary screen only.</p>{% endif %}</div>"""
 return render_template_string(page_shell_generic(body),result=result,company=company())
@app.route("/report")
@login_req
def report():
 co=company()
 if not co:return redirect("/companies")
 with conn() as c:
  r=c.execute("select * from recon where company=?",(co["id"],)).fetchone()
  tx=c.execute("select * from tx where company=? order by id",(co["id"],)).fetchall()
  done=c.execute("select count(*) from tasks where company=? and done=1",(co["id"],)).fetchone()[0]
 ab=r["bank"]+r["dit"]-r["cheques"];ak=r["book"]+r["interest"]-r["charges"]
 body="""<h1>Cash audit working paper</h1><div class=panel><h3>{{co.name}} · Period end {{co.year_end or 'not set'}}</h3><p>Adjusted bank: {{co.currency}} {{'%.2f'|format(ab)}}</p><p>Adjusted books: {{co.currency}} {{'%.2f'|format(ak)}}</p><p>Difference: {{'%.2f'|format(ab-ak)}} — {{'Balanced' if (ab-ak)|abs<0.01 else 'Out of balance'}}</p><p>Audit procedures completed: {{done}} / {{total}}</p><p>Transactions: {{tx|length}} · Matched: {{tx|selectattr('status','equalto','Matched')|list|length}} · Unmatched: {{tx|selectattr('status','equalto','Unmatched')|list|length}}</p><button class=noprint onclick=window.print()>Print / Save PDF</button><h3>Transactions</h3><table><tr><th>Date</th><th>Source</th><th>Description</th><th>Reference</th><th>Amount</th><th>Status</th></tr>{% for t in tx %}<tr><td>{{t.txdate}}</td><td>{{t.source}}</td><td>{{t.description}}</td><td>{{t.reference}}</td><td>{{'%.2f'|format(t.amount)}}</td><td>{{t.status}}</td></tr>{% endfor %}</table><h3>Auditor conclusion</h3><p>To be completed by the responsible auditor after evaluating sufficient appropriate audit evidence.</p><p class=muted>Automated matching is an aid only and does not constitute audit evidence or an audit opinion.</p></div>"""
 return render_template_string(page_shell_generic(body),co=co,ab=ab,ak=ak,done=done,total=len(CHECKS),tx=tx,company=co)
@app.route("/export")
@login_req
def export():
 co=company()
 with conn() as c:rows=c.execute("select source,txdate,description,reference,amount,status from tx where company=?",(co["id"],)).fetchall()
 s=io.StringIO();w=csv.writer(s);w.writerow(["source","date","description","reference","amount","status"]);w.writerows([tuple(x) for x in rows])
 b=io.BytesIO(("\ufeff"+s.getvalue()).encode());b.seek(0);return send_file(b,mimetype="text/csv",as_attachment=True,download_name="cashaudit_transactions.csv")
@app.route("/users",methods=["GET","POST"])
@login_req
def users():
 if session.get("role")!="admin":return "Admin only",403
 if request.method=="POST":
  try:
   with conn() as c:c.execute("insert into users(username,password,role) values(?,?,?)",(request.form["username"],generate_password_hash(request.form["password"]),request.form["role"]))
   flash("User created.")
  except:flash("Could not create user; username may already exist.")
 with conn() as c:rows=c.execute("select username,role from users").fetchall()
 body="""<h1>User management</h1><div class=panel><form method=post><label>Username</label><input name=username minlength=3 required><label>Temporary password (10+ chars)</label><input type=password name=password minlength=10 required><label>Role</label><select name=role><option>auditor</option><option>admin</option></select><button>Create user</button></form></div><div class=panel>{% for u in rows %}<p>{{u.username}} — {{u.role}}</p>{% endfor %}</div>"""
 return render_template_string(page_shell_generic(body),rows=rows,company=company())
@app.route("/password",methods=["GET","POST"])
@login_req
def password():
 if request.method=="POST":
  with conn() as c:u=c.execute("select * from users where id=?",(session["uid"],)).fetchone()
  if not check_password_hash(u["password"],request.form["old"]):flash("Current password incorrect.")
  elif len(request.form["new"])<10:flash("New password must be at least 10 characters.")
  else:
   with conn() as c:c.execute("update users set password=? where id=?",(generate_password_hash(request.form["new"]),session["uid"]))
   flash("Password updated.")
 body="""<h1>Change password</h1><div class=panel><form method=post><label>Current password</label><input type=password name=old required><label>New password (10+ characters)</label><input type=password name=new minlength=10 required><button>Update password</button></form></div>"""
 return render_template_string(page_shell_generic(body),company=company())

if __name__=="__main__":
 init();app.run(host="127.0.0.1",port=int(os.environ.get("PORT",5000)),debug=False)
