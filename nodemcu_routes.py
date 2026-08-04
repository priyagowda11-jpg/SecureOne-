"""
nodemcu_routes.py
─────────────────────────────────────────────────────────────────────────────
Flask Blueprint – ESP32 / NodeMCU ↔ SecureOne backend communication layer.

Endpoints (all prefixed /nodemcu):

  GET  /poll              – ESP32 polls for pending work
  POST /enroll_status     – ESP32 streams live enrollment steps
  POST /register_complete – ESP32 reports enrollment done (server-assigned ID)
  POST /verify_complete   – ESP32 reports verification result + confidence

Utility (called from web routes to queue work):

  queue_register(aadhaar, module='voting')  → job_id
  queue_verify(aadhaar, fingerprint_id, module='voting') → job_id
  get_latest_status(aadhaar)                → dict | None
  clear_queue()                             → None  (admin helper)
─────────────────────────────────────────────────────────────────────────────
"""

from flask import Blueprint, request, jsonify
from database import get_db
from datetime import datetime

nodemcu_bp = Blueprint('nodemcu', __name__, url_prefix='/nodemcu')

# ─────────────────────────────────────────────────────────────────────────────
# INTERNAL HELPERS (called by web routes in app.py)
# ─────────────────────────────────────────────────────────────────────────────

def _next_fingerprint_id() -> int:
    """
    Return the next safe fingerprint slot (1-199).
    Looks at the max fingerprint_id already used across ALL registry tables
    and increments by 1.  Falls back to 1 if nothing stored yet.
    """
    conn = get_db()
    tables = ['voter_registry', 'hospital_registry', 'pds_registry',
              'home_registry', 'airport_registry']
    max_id = 0
    for tbl in tables:
        try:
            row = conn.execute(
                f'SELECT MAX(fingerprint_id) FROM {tbl}'
            ).fetchone()
            if row and row[0] and row[0] > max_id:
                max_id = row[0]
        except Exception:
            pass
    conn.close()
    return min(max_id + 1, 199)   # cap at 199 (R307 sensor limit)


def queue_register(aadhaar: str, module: str = 'voting') -> int:
    """
    Add a REGISTER job to the queue.
    Cancels any previous pending/processing job for the same Aadhaar.
    Returns the new job id.
    """
    conn = get_db()
    # Cancel stale jobs for same Aadhaar
    conn.execute(
        "UPDATE nodemcu_queue SET status='cancelled' "
        "WHERE aadhaar=? AND status IN ('pending','processing')",
        (aadhaar,)
    )
    # Clear old status rows for this Aadhaar
    conn.execute('DELETE FROM nodemcu_status WHERE aadhaar=?', (aadhaar,))

    cursor = conn.execute(
        "INSERT INTO nodemcu_queue (aadhaar, action, module, status) "
        "VALUES (?,?,?,?)",
        (aadhaar, 'register', module, 'pending')
    )
    job_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return job_id


def queue_verify(aadhaar: str, fingerprint_id: int,
                 module: str = 'voting') -> int:
    """
    Add a VERIFY job to the queue.
    Returns the new job id.
    """
    conn = get_db()
    conn.execute(
        "UPDATE nodemcu_queue SET status='cancelled' "
        "WHERE aadhaar=? AND status IN ('pending','processing')",
        (aadhaar,)
    )
    conn.execute('DELETE FROM nodemcu_status WHERE aadhaar=?', (aadhaar,))

    cursor = conn.execute(
        "INSERT INTO nodemcu_queue "
        "(aadhaar, action, module, fingerprint_id, status) "
        "VALUES (?,?,?,?,?)",
        (aadhaar, 'verify', module, fingerprint_id, 'pending')
    )
    job_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return job_id


def get_latest_status(aadhaar: str) -> dict | None:
    """
    Return the most recent nodemcu_status row for an Aadhaar as a dict,
    or None if no status exists yet.
    Also returns queue state so the UI knows if the job is done.
    """
    conn = get_db()
    status_row = conn.execute(
        'SELECT * FROM nodemcu_status WHERE aadhaar=? '
        'ORDER BY id DESC LIMIT 1',
        (aadhaar,)
    ).fetchone()

    queue_row = conn.execute(
        "SELECT status FROM nodemcu_queue "
        "WHERE aadhaar=? ORDER BY id DESC LIMIT 1",
        (aadhaar,)
    ).fetchone()
    conn.close()

    if not status_row:
        return {
            'step'          : 'Waiting for ESP32...',
            'state'         : 'waiting',
            'queue_status'  : queue_row['status'] if queue_row else 'unknown',
            'fingerprint_id': None,
            'matched'       : None,
            'confidence'    : None,
        }

    return {
        'step'          : status_row['step'],
        'state'         : status_row['state'],
        'queue_status'  : queue_row['status'] if queue_row else 'unknown',
        'fingerprint_id': status_row['fingerprint_id'],
        'matched'       : status_row['matched'],
        'confidence'    : status_row['confidence'],
    }


# ─────────────────────────────────────────────────────────────────────────────
# ESP32-FACING ROUTES
# ─────────────────────────────────────────────────────────────────────────────

@nodemcu_bp.route('/poll', methods=['GET'])
def poll():
    """
    ESP32 calls this every ~1 s.
    Returns the oldest pending job (FIFO), marks it 'processing'.
    If nothing pending → {"action":"idle"}.
    """
    conn = get_db()
    job = conn.execute(
        "SELECT * FROM nodemcu_queue WHERE status='pending' "
        "ORDER BY id ASC LIMIT 1"
    ).fetchone()

    if not job:
        conn.close()
        return jsonify({'action': 'idle'})

    # Mark as processing
    conn.execute(
        "UPDATE nodemcu_queue SET status='processing', "
        "updated_at=CURRENT_TIMESTAMP WHERE id=?",
        (job['id'],)
    )
    conn.commit()
    conn.close()

    payload = {
        'action' : job['action'],
        'aadhaar': job['aadhaar'],
        'module' : job['module'],
        'job_id' : job['id'],
    }
    if job['action'] == 'verify' and job['fingerprint_id']:
        payload['fingerprint_id'] = job['fingerprint_id']

    return jsonify(payload)


@nodemcu_bp.route('/enroll_status', methods=['POST'])
def enroll_status():
    """
    ESP32 posts intermediate enrollment steps here so the web UI can
    show live progress.

    Body:
      { "aadhaar": "...", "status": "Place finger...", "job_id": 5 }
    """
    data = request.get_json(silent=True) or {}
    aadhaar = data.get('aadhaar', '').strip()
    step    = data.get('status', 'Processing...').strip()
    job_id  = data.get('job_id')

    if not aadhaar:
        return jsonify({'error': 'Missing aadhaar'}), 400

    # Map step text → state tag for the UI
    step_lower = step.lower()
    if any(w in step_lower for w in ['timeout', 'fail', 'error', 'not found']):
        state = 'error'
    elif any(w in step_lower for w in ['complete', 'done', 'success']):
        state = 'success'
    elif any(w in step_lower for w in ['place', 'remove', 'waiting', 'verifying']):
        state = 'waiting'
    else:
        state = 'info'

    conn = get_db()
    conn.execute(
        'INSERT INTO nodemcu_status (aadhaar, step, state) VALUES (?,?,?)',
        (aadhaar, step, state)
    )
    # Keep the queue 'processing'
    if job_id:
        conn.execute(
            "UPDATE nodemcu_queue SET updated_at=CURRENT_TIMESTAMP "
            "WHERE id=? AND status='processing'",
            (job_id,)
        )
    conn.commit()
    conn.close()

    return jsonify({'ok': True})


@nodemcu_bp.route('/register_complete', methods=['POST'])
def register_complete():
    """
    ESP32 posts when enrollment is finished.
    If fingerprint_id == -1  → failure.
    Otherwise server stores the NEXT safe ID it pre-calculated,
    ignores whatever random ID the ESP32 picked (server is source of truth).

    Body:
      { "aadhaar": "...", "fingerprint_id": <esp_id>, "job_id": 5 }

    Response (success):
      { "ok": true, "assigned_id": <server_id> }
    """
    data       = request.get_json(silent=True) or {}
    aadhaar    = data.get('aadhaar', '').strip()
    esp_fid    = int(data.get('fingerprint_id', -1))
    job_id     = data.get('job_id')

    if not aadhaar:
        return jsonify({'error': 'Missing aadhaar'}), 400

    conn = get_db()

    if esp_fid < 0:
        # Enrollment failed
        conn.execute(
            'INSERT INTO nodemcu_status (aadhaar, step, state) '
            'VALUES (?,?,?)',
            (aadhaar, 'Enrollment FAILED – please try again.', 'error')
        )
        if job_id:
            conn.execute(
                "UPDATE nodemcu_queue SET status='failed', "
                "updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (job_id,)
            )
        conn.commit()
        conn.close()
        return jsonify({'ok': False, 'error': 'Enrollment failed'}), 200

    # ── Server assigns the canonical ID ──────────────────────────────────────
    assigned_id = _next_fingerprint_id()

    # Update voter_registry (and any other module that might be queued)
    # Identify module from queue row
    job_row = conn.execute(
        'SELECT module FROM nodemcu_queue WHERE id=?', (job_id,)
    ).fetchone() if job_id else None
    module = job_row['module'] if job_row else 'voting'

    table_map = {
        'voting'  : 'voter_registry',
        'hospital': 'hospital_registry',
        'pds'     : 'pds_registry',
        'home'    : 'home_registry',
        'airport' : 'airport_registry',
    }
    tbl = table_map.get(module, 'voter_registry')

    conn.execute(
        f"UPDATE {tbl} SET fingerprint_id=?, fingerprint_status='ENROLLED' "
        f"WHERE aadhaar=?",
        (assigned_id, aadhaar)
    )

    # Log success status
    conn.execute(
        'INSERT INTO nodemcu_status (aadhaar, step, state, fingerprint_id) '
        'VALUES (?,?,?,?)',
        (aadhaar,
         f'✅ Fingerprint enrolled! ID assigned: {assigned_id}',
         'success',
         assigned_id)
    )

    if job_id:
        conn.execute(
            "UPDATE nodemcu_queue SET status='done', "
            "updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (job_id,)
        )

    conn.commit()
    conn.close()

    return jsonify({'ok': True, 'assigned_id': assigned_id})


@nodemcu_bp.route('/verify_complete', methods=['POST'])
def verify_complete():
    """
    ESP32 posts when fingerprint verification is done.

    Body:
      {
        "aadhaar"   : "...",
        "matched"   : true | false,
        "confidence": 120,          ← optional (0-255 from sensor)
        "job_id"    : 5
      }

    On MATCH  → sets fingerprint_status='MATCH'  in voter_registry
    On FAIL   → sets fingerprint_status='FAIL', logs fraud
    """
    data       = request.get_json(silent=True) or {}
    aadhaar    = data.get('aadhaar', '').strip()
    matched    = bool(data.get('matched', False))
    confidence = data.get('confidence')     # may be None
    job_id     = data.get('job_id')

    if not aadhaar:
        return jsonify({'error': 'Missing aadhaar'}), 400

    conn = get_db()

    job_row = conn.execute(
        'SELECT module FROM nodemcu_queue WHERE id=?', (job_id,)
    ).fetchone() if job_id else None
    module = job_row['module'] if job_row else 'voting'

    table_map = {
        'voting'  : 'voter_registry',
        'hospital': 'hospital_registry',
        'pds'     : 'pds_registry',
        'home'    : 'home_registry',
        'airport' : 'airport_registry',
    }
    tbl = table_map.get(module, 'voter_registry')

    if matched:
        new_fp_status = 'MATCH'
        step  = f'✅ Fingerprint MATCHED! Confidence: {confidence or "N/A"}'
        state = 'success'
    else:
        new_fp_status = 'FAIL'
        step  = f'❌ Fingerprint MISMATCH – Possible impersonation!'
        state = 'error'
        # Log fraud attempt
        conn.execute(
            'INSERT INTO fraud_logs (aadhaar, module, fraud_type, details) '
            'VALUES (?,?,?,?)',
            (aadhaar, module, 'IMPERSONATION',
             f'Fingerprint mismatch. Confidence: {confidence}')
        )

    conn.execute(
        f"UPDATE {tbl} SET fingerprint_status=? WHERE aadhaar=?",
        (new_fp_status, aadhaar)
    )
    conn.execute(
        'INSERT INTO nodemcu_status '
        '(aadhaar, step, state, matched, confidence) '
        'VALUES (?,?,?,?,?)',
        (aadhaar, step, state,
         1 if matched else 0,
         confidence)
    )

    if job_id:
        conn.execute(
            "UPDATE nodemcu_queue SET status='done', "
            "updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (job_id,)
        )

    conn.commit()
    conn.close()

    return jsonify({'ok': True, 'matched': matched})


# ─────────────────────────────────────────────────────────────────────────────
# WEB-UI AJAX ENDPOINT  (called by browser, not ESP32)
# ─────────────────────────────────────────────────────────────────────────────

@nodemcu_bp.route('/status/<aadhaar>', methods=['GET'])
def ajax_status(aadhaar):
    """
    Browser polls this every 2 s to get live fingerprint progress.
    Returns JSON consumed by the polling widget in voting templates.
    """
    result = get_latest_status(aadhaar)
    return jsonify(result)


# ─────────────────────────────────────────────────────────────────────────────
# ADMIN HELPERS
# ─────────────────────────────────────────────────────────────────────────────

@nodemcu_bp.route('/queue_status', methods=['GET'])
def queue_status():
    """Quick admin view of the queue (last 20 jobs)."""
    conn = get_db()
    jobs = conn.execute(
        'SELECT * FROM nodemcu_queue ORDER BY id DESC LIMIT 20'
    ).fetchall()
    conn.close()
    return jsonify([dict(j) for j in jobs])


@nodemcu_bp.route('/clear_queue', methods=['POST'])
def clear_queue_route():
    """Clear all pending/processing jobs (admin use)."""
    conn = get_db()
    conn.execute(
        "UPDATE nodemcu_queue SET status='cancelled' "
        "WHERE status IN ('pending','processing')"
    )
    conn.commit()
    conn.close()
    return jsonify({'ok': True, 'message': 'Queue cleared'})
