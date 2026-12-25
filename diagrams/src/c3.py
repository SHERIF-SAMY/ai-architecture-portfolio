import sys; import os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from dio import D
d=D('C3 Dual-Path','c3',1980,1100)
d.text(20,10,1900,30,'C3 · Dual-Path View: Path A offline (batch writes) vs Path B online (request reads)',20,True)
d.text(20,42,1900,22,'Same names as C1 and C2. Steps are numbered in order. The middle band is the only thing the two paths share: if it stays consistent, each path can change on its own. Red dashed = failure path.',12,color='#555')
d.zone(10,72,1960,330,'Path A · Offline (batch, nobody waits) · driven by Airflow DAGs (policy_ingest [hourly], fbt_nightly 02:00): batches of changed files, a failed step is retried','#2e7d32','#f1f8f1',False)
d.zone(10,412,1960,120,'Shared contract: written by Path A, read by Path B','#9673a6','#f7f2fa',False)
d.zone(10,542,1960,540,'Path B · Online (the customer waits): only reads, decides and answers','#6c8ebf','#eef3fb',False)
W,H=215,95
X=[20,265,510,755,1000,1245,1490,1735]
A=[('Content Admin','uploads / edits a policy\n(Word, PDF, scan, web page)','actor'),
   ('Airflow: pii_hash_on_write','Data Engineering DAG\nhash/mask phone, ID, IBAN,\ncard before anything is stored','cfg'),
   ('Object Storage','raw (PII-hashed) + parsed text\ndoc_id, version, sha256','store'),
   ('Ingestion Service: parse','batch of changed doc_ids;\ndigital → text; scans → Arabic\nOCR; help pages → crawl','svc'),
   ('Chunking & Metadata','heading-aware [~500 tok, 10%]\nFAQ = 1 chunk per Q&A\ndoc_id, version, section, lang','svc'),
   ('Sync check','sha256 changed → re-ingest doc_id,\ndelete old version chunks;\nremoved → delete by doc_id','svc'),
   ('Embedding Service (batch lane)','emb-v1 · [0→4] CPU workers\nfull re-index off-peak','ai')]
a=[d.box(X[i],115,W,H,t,dt,k,step=f'A{i+1}') for i,(t,dt,k) in enumerate(A)]
for i in range(len(a)-1): d.edge(a[i],a[i+1],'',kind='batch',exit=(1,0.5),entry=(0,0.5))
F=[('Operational DB (PostgreSQL)','orders written at checkout\n(OLTP, never queried by AI)','store'),
   ('CDC → Kafka → Flink','Debezium captures order rows\n+ widget events; cleans them','svc'),
   ('CDP (OLAP)','90 days of orders + events','store'),
   ('Airflow: fbt_nightly 02:00','co-purchase pairs per order:\nsupport, confidence, lift > 1','cfg'),
   ('Top-10 lists + fallbacks','fbt_top10 per item;\ncategory best-sellers for items\nwith < [20] orders','cfg')]
f=[d.box(X[i],255,W,H,t,dt,k,step=f'F{i+1}') for i,(t,dt,k) in enumerate(F)]
for i in range(len(f)-1): d.edge(f[i],f[i+1],'',kind='batch',exit=(1,0.5),entry=(0,0.5))
# shared
fs=d.box(510,428,W,92,'Feature Store','online Redis: fbt_top10\noffline: CDP tables','store')
cfg=d.box(1245,428,W,92,'Embedding model config','ONE pinned id: emb-v1\nread by A7 and B6','cfg')
vdb=d.box(1490,428,W,92,'Vector DB (Qdrant)','collection policies_emb-v1\n(name carries the model id)','store')
d.text(760,440,470,80,'Rule: Path B never reads the Operational DB, raw files or the CDP. It reads only these stores, so a slow batch job can never slow a customer.',11,color='#5b3a73')
d.edge(a[6],vdb,'A8 upsert chunks',kind='batch',exit=(0.5,1),entry=(0.5,0))
d.edge(cfg,a[6],'same model',kind='cfg',exit=(0.8,0),entry=(0.15,1),pts=[(1417,225),(1522,225)])
d.edge(f[4],fs,'F6 write offline + online',kind='batch',exit=(0.5,1),entry=(0.5,0),pts=[(1107,385),(617,385)])
# R row (FBT online)
R=[('Customer opens checkout','phone in the cart','actor'),
   ('Backend Service','loads cart + prices; calls\nGET /fbt in parallel','svc'),
   ('Recommendation Engine','reads fbt_top10 per cart item\nmerge, drop in-cart, top 4\ntimeout [120 ms] → best-sellers','svc'),
   ('Backend Service: stock','price + stock for 4 ids\n(1 primary-key query)','svc'),
   ('Widget shown + Event Collector','impressions, clicks, add-to-cart\n→ Kafka (async) → A/B test','new')]
r=[d.box(X[i],585,W,H,t,dt,k,step=f'R{i+1}') for i,(t,dt,k) in enumerate(R)]
for i in range(len(r)-1): d.edge(r[i],r[i+1],'',exit=(1,0.5),entry=(0,0.5))
d.edge(r[2],fs,'key lookup',exit=(0.5,0),entry=(0.5,1))
d.text(20,1030,1900,20,'UC1 · Frequently Bought Together (R1–R5): no model call on the request path, only a key lookup. P95 budget ≈ 250 ms of the 500 ms page SLO (Section C).',11,color='#1f3b70')
# Q rows (RAG online)
Q1=[('Customer message','"can I return headphones\nI opened?" (Arabic or English)','actor'),
    ('Backend Service','auth, user_id, conversation_id','svc'),
    ('Input Safeguard','guard-small + rules:\ninjection, topic, PII mask','ai'),
    ('Intent Gate','small talk · order status ·\npolicy question','ops'),
    ('Query Rewriting','summary + slots + last [6] turns\n→ standalone query JSON;\nsplit compound, ask if conflict','cfg'),
    ('Embedding Service (online lane)','same emb-v1, priority lane','ai'),
    ('Vector DB Top-K + Rerank','top-[20] → cross-encoder → [5]\nscore < [τ] → clarify / not found','store')]
q=[d.box(X[i],730,W,H,t,dt,k,step=f'B{i+1}') for i,(t,dt,k) in enumerate(Q1)]
for i in range(len(q)-1): d.edge(q[i],q[i+1],'',exit=(1,0.5),entry=(0,0.5))
q8=d.box(1490,880,W,H,'LLM Generation','via LLM Gateway: answer-large\nsystem rules + [5] chunks +\ncontext (≤ [6k] tokens), streamed','ai',step='B8')
q9=d.box(1245,880,W,H,'Output Safeguard','PII scrub; every fee, date,\namount must be in a chunk;\ncitation present?','ai',step='B9')
q10=d.box(1000,880,W,H,'Response + source','answer + policy title/version\nwrite turn · ask for rating','svc',step='B10')
chat=d.box(755,880,W,H,'Chatbot DB (PostgreSQL)','turns (PII-masked), summary,\nslots JSON per conversation','store')
oapi=d.box(510,880,W,H,'Order API (read-only tool)','refund / order status for the\nlogged-in user_id only','svc')
st=d.box(265,880,W,H,'Fixed reply','small talk / off-topic:\nno Vector DB, no LLM','ops')
fb=d.box(1735,730,W,H,'Rule-based fallback & handoff','no source, Vector DB or LLM down,\nfailed output check → fixed\nreply + human handoff','ai')
d.edge(q[6],q8,'',exit=(0.5,1),entry=(0.5,0))
d.edge(q8,q9,'',exit=(0,0.5),entry=(1,0.5))
d.edge(q9,q10,'pass',exit=(0,0.5),entry=(1,0.5))
d.edge(q10,chat,'write turn',exit=(0,0.5),entry=(1,0.5))
d.edge(chat,q[4],'read history',kind='cfg',exit=(0.8,0),entry=(0.3,1),pts=[(927,850),(1064,850)])
d.edge(q[3],oapi,'order status',exit=(0.25,1),entry=(0.6,0),pts=[(809,855),(639,855)])
d.edge(q[3],st,'small talk',exit=(0.08,1),entry=(0.5,0),pts=[(772,842),(372,842)])
d.edge(q[6],vdb,'search',exit=(0.5,0),entry=(0.5,1))
d.edge(q[5],cfg,'same model',kind='cfg',exit=(0.5,0),entry=(0.5,1))
d.edge(q[6],fb,'no source / down',kind='fail',exit=(1,0.5),entry=(0,0.5))
d.edge(q9,fb,'blocked',kind='fail',exit=(0.5,1),entry=(0.5,1),pts=[(1352,1010),(1842,1010)])
d.text(20,1052,1900,20,'UC2 · Policy & Refund Assistant (B1–B10): small talk and order status leave at B4 in < 300 ms with no LLM. Policy answers stream: first token ≈ [1.5 s], full answer P95 ≤ 4 s. Guardrails run on both sides of the LLM (ADR-0008).',11,color='#1f3b70')
d.save(sys.argv[1])
