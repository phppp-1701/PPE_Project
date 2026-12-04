import sqlite3
import os
import glob

db_path = os.path.expandvars(r"%LOCALAPPDATA%\PPEMonitor\ppe.db")
print(f"DB path: {db_path}, exists: {os.path.exists(db_path)}")
if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("DELETE FROM violation_events;")
    cur.execute("DELETE FROM event_evidence;")
    cur.execute("DELETE FROM event_history;")
    cur.execute("DELETE FROM event_feedback;")
    cur.execute("DELETE FROM monitoring_sessions;")
    cur.execute("DELETE FROM sources WHERE source_id LIKE '%gemini%' OR name LIKE '%gemini%';")
    cur.execute("UPDATE sources SET name='CAM-IP01 | Camera Fofu' WHERE source_id='cam0' OR name LIKE '%fofu%';")
    cur.execute("UPDATE sources SET name='CAM-USB01 | Webcam Laptop' WHERE source_id='webcam0' OR name LIKE '%laptop%' OR name='lapcam';")
    cur.execute("UPDATE sources SET name='CAM-USB02 | Webcam Phụ 1' WHERE source_id='webcam1';")
    cur.execute("UPDATE sources SET name='CAM-USB03 | Webcam Phụ 2' WHERE source_id='webcam2';")
    cur.execute("UPDATE sources SET name='VIDEO-DEMO01 | Video Mặc định' WHERE source_id='video';")
    cur.execute("UPDATE sources SET name='VIDEO-DEMO02 | Video 4 - Công trường 3 công nhân' WHERE source_id='video4';")
    cur.execute("UPDATE sources SET name='VIDEO-DEMO03 | Video 5 - Công trường bắt tay' WHERE source_id='video5';")
    cur.execute("UPDATE sources SET name='VIDEO-DEMO04 | Video 6 - Công trường cắt biên chân' WHERE source_id='video6';")
    conn.commit()
    cur.execute("VACUUM;")
    print("Remaining sources:")
    for r in cur.execute("SELECT source_id, name, source_type FROM sources;").fetchall():
        print(" ", r)
    conn.close()
    print("DB cleared and vacuumed successfully.")

evidence_dirs = [
    os.path.expandvars(r"%LOCALAPPDATA%\PPEMonitor\evidence"),
    r"outputs\evidence",
    r"outputs\test_runs"
]
for ed in evidence_dirs:
    if os.path.exists(ed):
        files = glob.glob(os.path.join(ed, "*.*"))
        count = 0
        for f in files:
            try:
                os.remove(f)
                count += 1
            except Exception:
                pass
        print(f"Cleared {count} files in {ed}")
