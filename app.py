from flask import Flask, render_template, request, session, redirect, url_for, flash, jsonify
import email_utils
import ai_utils
import os
from datetime import timedelta
import database

app = Flask(__name__)
app.secret_key = 'super_secret_key'
app.permanent_session_lifetime = timedelta(minutes=60)

# 1. 로그인 페이지 (GET)
@app.route('/')
def login_page():
    return render_template('login.html')

# 2. 로그인 처리 및 대시보드 (POST/GET)
@app.route('/dashboard', methods=['POST', 'GET'])
def dashboard():
    session.permanent = True  # Refresh session lifetime on each request
    
    # 세션에서 정보 확인
    if request.method == 'GET':
        if 'email_id' not in session:
            return redirect(url_for('login_page'))
        
        email_id = session['email_id']
        email_pw = session['email_pw']
        server = session['server']
        api_key = session['api_key']
    else:
        # POST 요청: 로그인 폼 제출
        server = request.form['server']
        email_id = request.form['email'].strip()
        email_pw = request.form['password'].strip()
        api_key = request.form['apikey'].strip()

    # ---------------------------------------------------
    # [1단계] 이메일 서버(IMAP) 로그인 & 이메일 가져오기
    # ---------------------------------------------------
    # Priority Filtering Check
    priority_filter = request.args.get('priority')
    if priority_filter:
        # If filtering by priority, fetch from DB instead of IMAP
        emails = database.get_emails_by_priority(priority_filter)
        return render_template('dashboard.html', emails=emails)

    mail = email_utils.connect_imap(server, email_id, email_pw)
    if not mail:
        if request.method == 'POST':
            flash("이메일 로그인 실패! 아이디와 앱 비밀번호를 확인해주세요.")
            return redirect(url_for('login_page'))
        else:
            # 세션은 있는데 연결이 안 되면 다시 로그인 유도
            session.clear()
            return redirect(url_for('login_page'))

    # 검색어 처리
    search_keyword = request.args.get('search', '')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')

    folder = request.args.get('folder', 'INBOX')
    # Map common names to IMAP folders if needed
    imap_folder = folder
    if folder == 'Sent Items' or folder == '보낸 편지함':
         # Attempt to guess or use standard. Gmail uses "[Gmail]/Sent Mail" or "[Gmail]/Sent"
         # Outlook uses "Sent Items" or "Sent"
         # For MVP we default to "Sent Items" if server is outlook, "[Gmail]/Sent Mail" if gmail
         if 'gmail' in server.lower():
             imap_folder = '[Gmail]/Sent Mail'
         else:
             imap_folder = 'Sent Items'
    elif folder == 'Drafts' or folder == '임시 보관함':
         if 'gmail' in server.lower():
             imap_folder = '[Gmail]/Drafts'
         else:
             imap_folder = 'Drafts'
    elif folder == 'Deleted Items' or folder == '휴지통':
         if 'gmail' in server.lower():
             imap_folder = '[Gmail]/Trash'
         else:
             imap_folder = 'Deleted Items'

    try:
        emails = email_utils.fetch_emails(mail, folder=imap_folder, limit=15, keyword=search_keyword, start_date=start_date, end_date=end_date)
    except Exception as e:
        flash(f"이메일 가져오기 실패: {e}")
        emails = []
    
    mail.logout()

    # ---------------------------------------------------
    # [2단계] Gemini API 설정 (세션 저장)
    # ---------------------------------------------------
    if api_key:
        ai_utils.configure_gemini(api_key)
    
    # 세션 저장 (로그인 시에만, 혹은 갱신)
    session['email_id'] = email_id
    session['email_pw'] = email_pw
    session['server'] = server
    session['api_key'] = api_key

    return render_template('dashboard.html', emails=emails)


# 3. AI 분석 endpoint (AJAX)
@app.route('/api/analyze', methods=['POST'])
def analyze_email_api():
    if 'api_key' not in session:
        return jsonify({"error": "No API Key provided"}), 401
    
    content = request.json.get('content')
    if not content:
        return jsonify({"error": "No content to analyze"}), 400

    # AI 설정 확인
    ai_utils.configure_gemini(session['api_key'])
    
    result = ai_utils.analyze_email(content)
    
    # Save to DB
    # We need additional info (Subject, Date, Sender) which is not passed here currently.
    # We will pass it from client side in the request body for simplicity
    meta = request.json.get('meta', {})
    email_id = request.json.get('email_id')
    
    if email_id:
        save_data = result.copy()
        save_data['subject'] = meta.get('subject')
        save_data['sender'] = meta.get('sender')
        save_data['date'] = meta.get('date')
        database.save_analysis(email_id, save_data)

    return jsonify(result)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login_page'))

if __name__ == '__main__':
    # 맥북 포트 충돌 방지를 위해 5001번 사용
    app.run(debug=True, port=5001)