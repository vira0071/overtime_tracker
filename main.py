from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from datetime import datetime, date, time, timedelta
from pathlib import Path
import sqlite3, csv, io, math

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "overtime.db"

app = FastAPI(title="Overtime Tracker", version="1.0.0")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY CHECK(id=1),
            monthly_salary INTEGER NOT NULL DEFAULT 5190000,
            workweek_days INTEGER NOT NULL DEFAULT 5
        )""")
        con.execute("""INSERT OR IGNORE INTO settings(id, monthly_salary, workweek_days)
                       VALUES(1, 5190000, 5)""")
        con.execute("""CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            work_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            duration_minutes INTEGER NOT NULL,
            day_type TEXT NOT NULL,
            amount INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS timer (
            id INTEGER PRIMARY KEY CHECK(id=1),
            started_at TEXT
        )""")
        con.execute("INSERT OR IGNORE INTO timer(id, started_at) VALUES(1, NULL)")

init_db()

class SettingsIn(BaseModel):
    monthly_salary: int = Field(gt=0)
    workweek_days: int = Field(ge=5, le=6)

class RecordIn(BaseModel):
    work_date: date
    start_time: str
    end_time: str
    day_type: str

def get_settings():
    with db() as con:
        row = con.execute("SELECT monthly_salary, workweek_days FROM settings WHERE id=1").fetchone()
    return dict(row)

def parse_clock(value):
    try:
        return datetime.strptime(value, "%H:%M").time()
    except ValueError:
        raise HTTPException(400, "Format jam harus HH:MM.")

def duration_for(start, end):
    start_dt = datetime.combine(date.today(), start)
    end_dt = datetime.combine(date.today(), end)
    if end_dt <= start_dt:
        end_dt += timedelta(days=1)
    minutes = int((end_dt - start_dt).total_seconds() // 60)
    if minutes <= 0 or minutes > 24 * 60:
        raise HTTPException(400, "Durasi lembur harus lebih dari 0 dan maksimal 24 jam.")
    return minutes

def calculate_overtime(monthly_salary, minutes, day_type, workweek_days):
    hourly = monthly_salary / 173
    hours = minutes / 60
    if day_type == "workday":
        first = min(hours, 1)
        rest = max(hours - 1, 0)
        amount = hourly * (first * 1.5 + rest * 2)
    elif day_type == "holiday":
        if workweek_days == 6:
            first_band, second_band = 7, 1
        else:
            first_band, second_band = 8, 1
        band1 = min(hours, first_band)
        band2 = min(max(hours - first_band, 0), second_band)
        band3 = max(hours - first_band - second_band, 0)
        amount = hourly * (band1 * 2 + band2 * 3 + band3 * 4)
    else:
        raise HTTPException(400, "Jenis hari tidak valid.")
    return int(math.floor(amount + 0.5))

def serialize(row):
    return {
        "id": row["id"], "work_date": row["work_date"],
        "start_time": row["start_time"], "end_time": row["end_time"],
        "duration_minutes": row["duration_minutes"], "duration_hours": round(row["duration_minutes"]/60, 2),
        "day_type": row["day_type"], "amount": row["amount"]
    }

def get_records():
    with db() as con:
        rows = con.execute("SELECT * FROM records ORDER BY work_date DESC, id DESC").fetchall()
    return [serialize(r) for r in rows]

def warning_for(work_date, minutes):
    records = get_records()
    day_total = minutes + sum(r["duration_minutes"] for r in records if r["work_date"] == work_date.isoformat())
    iso = work_date.isocalendar()
    week_total = minutes + sum(
        r["duration_minutes"] for r in records
        if date.fromisoformat(r["work_date"]).isocalendar()[:2] == iso[:2]
    )
    warnings = []
    if day_total > 4 * 60:
        warnings.append("Total lembur pada tanggal ini melebihi 4 jam.")
    if week_total > 18 * 60:
        warnings.append("Total lembur pada minggu ini melebihi 18 jam.")
    return warnings, day_total, week_total

@app.get("/")
def home():
    return FileResponse(ROOT / "static" / "index.html")

@app.get("/api/settings")
def settings():
    return get_settings()

@app.put("/api/settings")
def update_settings(payload: SettingsIn):
    with db() as con:
        con.execute("UPDATE settings SET monthly_salary=?, workweek_days=? WHERE id=1",
                    (payload.monthly_salary, payload.workweek_days))
    return get_settings()

@app.get("/api/records")
def records(month: str | None = None):
    items = get_records()
    if month:
        try:
            datetime.strptime(month, "%Y-%m")
        except ValueError:
            raise HTTPException(400, "Format bulan harus YYYY-MM.")
        items = [r for r in items if r["work_date"].startswith(month)]
    return items

@app.post("/api/records")
def add_record(payload: RecordIn):
    if payload.day_type not in ("workday", "holiday"):
        raise HTTPException(400, "Pilih jenis hari kerja atau hari libur.")
    start, end = parse_clock(payload.start_time), parse_clock(payload.end_time)
    minutes = duration_for(start, end)
    cfg = get_settings()
    amount = calculate_overtime(cfg["monthly_salary"], minutes, payload.day_type, cfg["workweek_days"])
    warnings, day_total, week_total = warning_for(payload.work_date, minutes)
    with db() as con:
        cur = con.execute("""INSERT INTO records(work_date,start_time,end_time,duration_minutes,day_type,amount,created_at)
            VALUES(?,?,?,?,?,?,?)""", (payload.work_date.isoformat(), payload.start_time, payload.end_time,
            minutes, payload.day_type, amount, datetime.now().isoformat(timespec="seconds")))
        record_id = cur.lastrowid
        row = con.execute("SELECT * FROM records WHERE id=?", (record_id,)).fetchone()
    return {"record": serialize(row), "warnings": warnings, "daily_minutes": day_total, "weekly_minutes": week_total}

@app.delete("/api/records/{record_id}")
def delete_record(record_id: int):
    with db() as con:
        cur = con.execute("DELETE FROM records WHERE id=?", (record_id,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Catatan tidak ditemukan.")
    return {"ok": True}

@app.get("/api/summary")
def summary():
    items = get_records()
    now_month = date.today().strftime("%Y-%m")
    month_items = [r for r in items if r["work_date"].startswith(now_month)]
    total_minutes = sum(r["duration_minutes"] for r in month_items)
    total_amount = sum(r["amount"] for r in month_items)
    by_day = {}
    for r in month_items:
        by_day[r["work_date"]] = by_day.get(r["work_date"], 0) + r["duration_minutes"] / 60
    return {"month": now_month, "total_minutes": total_minutes, "total_hours": round(total_minutes/60,2),
            "total_amount": total_amount, "count": len(month_items),
            "chart": [{"date": k, "hours": round(v,2)} for k,v in sorted(by_day.items())]}

@app.get("/api/timer")
def timer_status():
    with db() as con:
        row = con.execute("SELECT started_at FROM timer WHERE id=1").fetchone()
    return {"started_at": row["started_at"]}

@app.post("/api/timer/start")
def timer_start():
    with db() as con:
        row = con.execute("SELECT started_at FROM timer WHERE id=1").fetchone()
        if row["started_at"]:
            raise HTTPException(409, "Pencatat waktu sedang berjalan. Selesaikan terlebih dahulu.")
        started = datetime.now().replace(second=0, microsecond=0).isoformat(timespec="minutes")
        con.execute("UPDATE timer SET started_at=? WHERE id=1", (started,))
    return {"started_at": started}

@app.post("/api/timer/stop")
def timer_stop(day_type: str = "workday"):
    if day_type not in ("workday", "holiday"):
        raise HTTPException(400, "Jenis hari tidak valid.")
    with db() as con:
        row = con.execute("SELECT started_at FROM timer WHERE id=1").fetchone()
        if not row["started_at"]:
            raise HTTPException(409, "Belum ada pencatat waktu yang berjalan.")
        started = datetime.fromisoformat(row["started_at"])
        ended = datetime.now().replace(second=0, microsecond=0)
        if ended <= started:
            raise HTTPException(400, "Waktu selesai tidak valid.")
        minutes = int((ended-started).total_seconds()//60)
        if minutes > 24*60:
            raise HTTPException(400, "Durasi melebihi 24 jam. Periksa pencatat waktu.")
        cfg = get_settings()
        amount = calculate_overtime(cfg["monthly_salary"], minutes, day_type, cfg["workweek_days"])
        work_date = started.date()
        warnings, day_total, week_total = warning_for(work_date, minutes)
        cur = con.execute("""INSERT INTO records(work_date,start_time,end_time,duration_minutes,day_type,amount,created_at)
            VALUES(?,?,?,?,?,?,?)""", (work_date.isoformat(), started.strftime("%H:%M"), ended.strftime("%H:%M"),
            minutes, day_type, amount, datetime.now().isoformat(timespec="seconds")))
        rec = con.execute("SELECT * FROM records WHERE id=?", (cur.lastrowid,)).fetchone()
        con.execute("UPDATE timer SET started_at=NULL WHERE id=1")
    return {"record": serialize(rec), "warnings": warnings}

@app.get("/api/export.csv")
def export_csv(month: str | None = None):
    items = list(reversed(get_records()))
    if month:
        try:
            datetime.strptime(month, "%Y-%m")
        except ValueError:
            raise HTTPException(400, "Format bulan harus YYYY-MM.")
        items = [r for r in items if r["work_date"].startswith(month)]

    output = io.StringIO(newline="")
    # Titik koma cocok dengan pengaturan pemisah daftar yang umum pada Excel Indonesia.
    writer = csv.writer(output, delimiter=";", lineterminator="\r\n")
    writer.writerow(["Tanggal", "Mulai", "Selesai", "Durasi (jam)", "Jenis hari", "Estimasi upah (Rp)"])
    for r in items:
        duration = f"{r['duration_hours']:.2f}".replace(".", ",")
        writer.writerow([r["work_date"], r["start_time"], r["end_time"], duration,
                         "Hari kerja" if r["day_type"] == "workday" else "Hari libur", r["amount"]])
    total_hours = sum(r["duration_minutes"] for r in items) / 60
    total_duration = f"{total_hours:.2f}".replace(".", ",")
    writer.writerow(["TOTAL", "", "", total_duration, "", sum(r["amount"] for r in items)])
    data = "\ufeff" + output.getvalue()
    filename = f"rekap_lembur_{month}.csv" if month else "rekap_lembur_semua.csv"
    return StreamingResponse(iter([data]), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=False)
