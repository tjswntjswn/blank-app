import imaplib
import email
from email.header import decode_header
import datetime

def connect_imap(server, email_id, email_pw):
    """
    Connects to the IMAP server and logs in.
    """
    imap_host = "imap.gmail.com" if server == "gmail" else "outlook.office365.com"
    try:
        mail = imaplib.IMAP4_SSL(imap_host)
        mail.login(email_id, email_pw)
        return mail
    except Exception as e:
        print(f"Connection failed: {e}")
        return None

def get_email_body(msg):
    """
    Extracts the plain text body from the email message.
    """
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition"))
            if content_type == "text/plain" and "attachment" not in content_disposition:
                try:
                    body = part.get_payload(decode=True).decode()
                except:
                    pass
    else:
        try:
            body = msg.get_payload(decode=True).decode()
        except:
            pass
    return body

from email.utils import parsedate_to_datetime
import locale

def format_date_korean(date_str):
    try:
        dt = parsedate_to_datetime(date_str)
        # Weekday translation
        weekdays = ["월", "화", "수", "목", "금", "토", "일"]
        weekday = weekdays[dt.weekday()]
        return f"{dt.year}년 {dt.month:02d}월 {dt.day:02d}일 ({weekday}) {dt.hour:02d}:{dt.minute:02d}:{dt.second:02d}"
    except Exception as e:
        return date_str

def convert_to_imap_date(date_str):
    """
    Convert YYYY-MM-DD to DD-Mon-YYYY (IMAP format)
    """
    try:
        dt = datetime.datetime.strptime(date_str, "%Y-%m-%d")
        return dt.strftime("%d-%b-%Y")
    except:
        return None

def fetch_emails(mail, folder="INBOX", limit=10, keyword=None, start_date=None, end_date=None):
    """
    Fetches emails with optional keyword and date range filtering.
    """
    emails_list = []
    try:
        mail.select(folder)
        
        # Build Search Criteria
        criteria = []
        if keyword:
            # SEARCH SUBJECT "keyword"
            # Note: partial matches might depend on server implementation often need wildcards or charset
            criteria.append(f'(SUBJECT "{keyword}")')
        
        if start_date:
            imap_date = convert_to_imap_date(start_date)
            if imap_date:
                criteria.append(f'(SINCE "{imap_date}")')
        
        if end_date:
            imap_date = convert_to_imap_date(end_date)
            if imap_date:
                criteria.append(f'(BEFORE "{imap_date}")')
        
        search_query = " ".join(criteria) if criteria else "ALL"
        
        # Search for emails
        # Use charset UTF-8 for better compatibility with non-ascii keywords
        if keyword:
             status, messages = mail.search("UTF-8", search_query)
        else:
             status, messages = mail.search(None, search_query)

        if status != "OK":
            return []

        email_ids = messages[0].split()
        # Get the latest 'limit' emails
        latest_email_ids = email_ids[-limit:]
        
        # Fetch in reverse order (newest first)
        for e_id in reversed(latest_email_ids):
            try:
                _, msg_data = mail.fetch(e_id, "(RFC822)")
                for response_part in msg_data:
                    if isinstance(response_part, tuple):
                        msg = email.message_from_bytes(response_part[1])
                        
                        # Decode Subject
                        subject, encoding = decode_header(msg["Subject"])[0]
                        if isinstance(subject, bytes):
                            subject = subject.decode(encoding if encoding else "utf-8")
                        
                        # Decode Sender
                        sender = msg.get("From")
                        
                        # Get Date and Format
                        raw_date = msg.get("Date")
                        formatted_date = format_date_korean(raw_date)

                        # Get Body
                        body = get_email_body(msg)

                        emails_list.append({
                            "id": e_id.decode(),
                            "subject": subject,
                            "sender": sender,
                            "date": formatted_date,
                            "body": body[:500] + "..." if len(body) > 500 else body, # Truncate for preview
                            "full_body": body
                        })
            except Exception as e:
                print(f"Error fetching email {e_id}: {e}")
                continue
                
    except Exception as e:
        print(f"Error in fetch_emails: {e}")
        
    return emails_list
