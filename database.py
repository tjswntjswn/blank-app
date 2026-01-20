import json
import os

DB_FILE = 'email_analysis_db.json'

def load_db():
    if not os.path.exists(DB_FILE):
        return {}
    try:
        with open(DB_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return {}

def save_db(data):
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def save_analysis(email_id, analysis_data):
    """
    Saves or updates analysis for an email ID.
    analysis_data should include: priority, category, summary, todo_list, AND metadata (subject, sender, date)
    """
    db = load_db()
    db[email_id] = analysis_data
    save_db(db)

def get_emails_by_priority(priority):
    """
    Returns a list of emails matching the priority (case-insensitive).
    """
    db = load_db()
    result = []
    target_p = priority.lower()
    
    for eid, data in db.items():
        if data.get('priority', '').lower() == target_p:
            # Reconstruct an email-like object
            result.append({
                "id": eid,
                "subject": data.get('subject', 'No Subject'),
                "sender": data.get('sender', 'Unknown'),
                "date": data.get('date', ''),
                "body": data.get('summary', ''), # Show summary as preview
                "full_body": "", # Not stored fully
                "tags": {
                   "priority": data.get('priority'),
                   "category": data.get('category')
                }
            })
    # Sort by date descending? (Assuming date string might not be sortable easily, we append as is)
    # Ideally, we'd sort, but for MVP just return list
    return result
