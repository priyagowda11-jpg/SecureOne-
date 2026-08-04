from database import get_db
from datetime import datetime

def log_fraud(aadhaar, fraud_type, details='', module='voting'):
    conn = get_db()
    conn.execute(
        'INSERT INTO fraud_logs (aadhaar, module, fraud_type, details) VALUES (?,?,?,?)',
        (aadhaar, module, fraud_type, details)
    )
    conn.commit()
    conn.close()

def verify_voter(aadhaar, current_location):
    conn = get_db()
    voter = conn.execute(
        'SELECT * FROM voter_registry WHERE aadhaar=?', (aadhaar,)
    ).fetchone()
    conn.close()

    if not voter:
        return {'status': 'NOT_FOUND', 'message': 'Aadhaar not registered in voter registry.'}

    # Age check
    dob = datetime.strptime(voter['dob'], '%Y-%m-%d')
    age = (datetime.now() - dob).days // 365
    if age < 18:
        log_fraud(aadhaar, 'UNDERAGE', f'Age: {age}')
        return {'status': 'UNDERAGE', 'message': f'Voter is underage (Age: {age}).'}

    # Already voted
    if voter['has_voted']:
        log_fraud(aadhaar, 'DUPLICATE', 'Attempted to vote again.')
        return {'status': 'DUPLICATE', 'message': 'This Aadhaar has already cast a vote.'}

    # Fingerprint check
    if voter['fingerprint_status'] != 'MATCH':
        return {'status': 'IMPERSONATION', 'message': 'Fingerprint not verified. Possible impersonation.'}

    # Location check
    registered_location = voter['location'].strip().lower()
    current_loc = current_location.strip().lower()

    if registered_location != current_loc:
        return {
            'status': 'MIGRATED',
            'message': f'Migrated voter detected. Registered: {voter["location"]} → Current: {current_location}',
            'voter': dict(voter)
        }

    return {'status': 'VERIFIED', 'message': 'Voter verified successfully.', 'voter': dict(voter)}

def check_duplicate_ration(aadhaar, distribution_date):
    conn = get_db()
    existing = conn.execute(
        'SELECT * FROM pds_transactions WHERE aadhaar=? AND distribution_date=?',
        (aadhaar, distribution_date)
    ).fetchone()
    conn.close()
    return existing is not None

def check_hospital_fraud(aadhaar, insurance_id):
    conn = get_db()
    # Check multiple insurance claims in same month
    current_month = datetime.now().strftime('%Y-%m')
    claims = conn.execute(
        "SELECT COUNT(*) as cnt FROM hospital_records WHERE aadhaar=? AND insurance_claimed=1 AND strftime('%Y-%m', timestamp)=?",
        (aadhaar, current_month)
    ).fetchone()
    conn.close()
    if claims and claims['cnt'] >= 2:
        return True, 'Multiple insurance claims this month'
    return False, ''

def check_blacklisted_passenger(aadhaar):
    conn = get_db()
    passenger = conn.execute(
        'SELECT is_blacklisted FROM airport_registry WHERE aadhaar=?', (aadhaar,)
    ).fetchone()
    conn.close()
    if passenger and passenger['is_blacklisted']:
        return True
    return False
