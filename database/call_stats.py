import aiosqlite
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo
from config.settings import DATABASE_PATH

TEHRAN = ZoneInfo("Asia/Tehran")

def _connect():
    return aiosqlite.connect(DATABASE_PATH)

def _now(): return int(datetime.now(TEHRAN).timestamp())

def _period_bounds(period="daily"):
    now = datetime.now(TEHRAN)
    if period == "all": return None, None
    date = now.date() if period == "daily" else now.date() - timedelta(days=now.weekday())
    if period not in {"daily", "weekly"}: raise ValueError("period باید daily، weekly یا all باشد")
    return int(datetime.combine(date, time.min, tzinfo=TEHRAN).timestamp()), int(now.timestamp())

async def init_call_stats():
    async with _connect() as db:
        await db.execute("CREATE TABLE IF NOT EXISTS call_sessions (id INTEGER PRIMARY KEY AUTOINCREMENT,chat_id INTEGER NOT NULL,user_id INTEGER NOT NULL,call_id INTEGER NOT NULL,joined_at INTEGER NOT NULL,left_at INTEGER,duration INTEGER DEFAULT 0)")
        await db.execute("CREATE TABLE IF NOT EXISTS call_tracking (call_id INTEGER PRIMARY KEY,chat_id INTEGER NOT NULL,access_hash INTEGER,started_at INTEGER NOT NULL,ended_at INTEGER)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_call_sessions_user ON call_sessions(chat_id,user_id)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_call_sessions_period ON call_sessions(chat_id,joined_at,left_at)")
        await db.execute("UPDATE call_sessions SET left_at=joined_at,duration=0 WHERE left_at IS NULL AND id NOT IN (SELECT MAX(id) FROM call_sessions WHERE left_at IS NULL GROUP BY chat_id,user_id,call_id)")
        await db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_one_open_call_session ON call_sessions(chat_id,user_id,call_id) WHERE left_at IS NULL")
        await db.commit()

async def start_call(chat_id,call_id,access_hash=None,started_at=None):
    async with _connect() as db:
        await db.execute("INSERT INTO call_tracking(call_id,chat_id,access_hash,started_at,ended_at) VALUES(?,?,?,?,NULL) ON CONFLICT(call_id) DO UPDATE SET chat_id=excluded.chat_id,access_hash=excluded.access_hash,ended_at=NULL",(call_id,chat_id,access_hash,int(started_at or _now()))); await db.commit()

async def end_call(chat_id,call_id,ended_at=None):
    ended_at=int(ended_at or _now())
    async with _connect() as db:
        await db.execute("UPDATE call_sessions SET left_at=?,duration=MAX(0,?-joined_at) WHERE chat_id=? AND call_id=? AND left_at IS NULL",(ended_at,ended_at,chat_id,call_id)); await db.execute("UPDATE call_tracking SET ended_at=? WHERE chat_id=? AND call_id=?",(ended_at,chat_id,call_id)); await db.commit()

async def user_joined_call(chat_id,user_id,call_id,joined_at=None):
    async with _connect() as db:
        async with db.execute("SELECT id FROM call_sessions WHERE chat_id=? AND user_id=? AND call_id=? AND left_at IS NULL LIMIT 1",(chat_id,user_id,call_id)) as cur: row=await cur.fetchone()
        if row:return row["id"]
        cur=await db.execute("INSERT INTO call_sessions(chat_id,user_id,call_id,joined_at,left_at,duration) VALUES(?,?,?,?,NULL,0)",(chat_id,user_id,call_id,int(joined_at or _now()))); await db.commit(); return cur.lastrowid

async def user_left_call(chat_id,user_id,call_id,left_at=None):
    left_at=int(left_at or _now())
    async with _connect() as db: await db.execute("UPDATE call_sessions SET left_at=?,duration=MAX(0,?-joined_at) WHERE chat_id=? AND user_id=? AND call_id=? AND left_at IS NULL",(left_at,left_at,chat_id,user_id,call_id)); await db.commit()

async def close_open_sessions(chat_id=None,closed_at=None):
    closed_at=int(closed_at or _now()); query="UPDATE call_sessions SET left_at=?,duration=MAX(0,?-joined_at) WHERE left_at IS NULL"; params=[closed_at,closed_at]
    if chat_id is not None: query+=" AND chat_id=?"; params.append(chat_id)
    async with _connect() as db: await db.execute(query,params); await db.commit()

async def _aggregate(chat_id,period="daily",user_id=None,limit=30):
    start,end=_period_bounds(period); now=_now(); where="chat_id=?"; params=[chat_id]
    if user_id is not None: where+=" AND user_id=?"; params.append(user_id)
    if start is not None: where+=" AND joined_at<? AND COALESCE(left_at,?)>?"; params.extend([end,now,start])
    query=f"SELECT user_id,SUM(CASE WHEN left_at IS NULL THEN MAX(0,?-joined_at) ELSE duration END) seconds,COUNT(DISTINCT call_id) calls,COUNT(DISTINCT date(joined_at,'unixepoch','localtime')) days FROM call_sessions WHERE {where} GROUP BY user_id ORDER BY seconds DESC LIMIT ?"
    async with _connect() as db:
        async with db.execute(query,[now,*params,max(1,min(int(limit),100))]) as cur: rows=await cur.fetchall()
    return [{"rank":i,"user_id":r["user_id"],"seconds":r["seconds"] or 0,"calls":r["calls"] or 0,"days":r["days"] or 0} for i,r in enumerate(rows,1)]

async def get_user_call_stats(chat_id,user_id):
    rows=await _aggregate(chat_id,"all",user_id,1); item=rows[0] if rows else {"seconds":0,"calls":0,"days":0}
    async with _connect() as db:
        async with db.execute("SELECT COALESCE(SUM(CASE WHEN left_at IS NULL THEN MAX(0,?-joined_at) ELSE duration END),0) FROM call_sessions WHERE chat_id=?",(_now(),chat_id)) as cur: total=(await cur.fetchone())[0]
    item["percent"]=round(item["seconds"]*100/total,2) if total else 0.0; return item

async def get_call_leaderboard(chat_id,period="daily",limit=30): return await _aggregate(chat_id,period,None,limit)

async def get_group_call_summary(chat_id,period="daily"):
    rows=await _aggregate(chat_id,period,None,100); return {"users":len(rows),"calls":sum(x["calls"] for x in rows),"seconds":sum(x["seconds"] for x in rows)}

def format_duration(seconds):
    h,rem=divmod(max(0,int(seconds or 0)),3600); m,s=divmod(rem,60); parts=[]
    if h: parts.append(f"{h} ساعت")
    if m: parts.append(f"{m} دقیقه")
    if s or not parts: parts.append(f"{s} ثانیه")
    return " و ".join(parts)


async def get_call_chat_id(call_id):
    async with _connect() as db:
        async with db.execute("SELECT chat_id FROM call_tracking WHERE call_id=? LIMIT 1", (call_id,)) as cur:
            row = await cur.fetchone()
    return row["chat_id"] if row else None
