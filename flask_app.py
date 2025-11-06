import json
from flask import Flask, request, render_template, jsonify, send_file, session, redirect, url_for
import time
import requests
from datetime import datetime, timedelta
from io import BytesIO
import os
from profil_sorgula import profili_sorgula
from log_in import giris_yap
from token_manager import token_manager

app = Flask(__name__)
app.secret_key = 'seho_secret_key_2025'  # Session için gerekli

# Dosyanın bulunduğu dizini otomatik tespit et
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ✅ ANLIK TOKEN SİSTEMİ AKTİF!
# Eski token.json sistemi kaldırıldı → Yeni tokens.json (multi-account)
# token_manager her istekte dosyadan anlık okuma yapıyor
# PythonAnywhere'de reload GEREKMİYOR! 🎉

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/get_data', methods=['POST'])
def get_data():
    try:
        date_str = request.form['date']
        time_str = request.form['time']
        maxo = request.form['max']
        datetime_str = f"{date_str} {time_str}"
        datetime_obj = datetime.strptime(datetime_str, '%Y-%m-%d %H:%M')

        group = request.form['group']
        grup_ids = {
            'begeni1': '340282366841710301281159538622628703126',
            'begeni2': '340282366841710301281160514595477770576',
            'zirveyorum1': '340282366841710301281156982018321100464',
            'zirveyorum2': '340282366841710301281176651461280340717'
        }
        grup_id = grup_ids.get(group)
        if not grup_id:
            return "Geçersiz grup seçimi"

        timestamp_start = int(time.mktime((datetime_obj - timedelta(hours=3)).timetuple()) * 1_000_000)
        timestamp_end = int(time.mktime((datetime_obj + timedelta(days=1) - timedelta(hours=3)).timetuple()) * 1_000_000)

        params = {
            'min_timestamp': str(timestamp_start),
            'max_timestamp': str(timestamp_end),
            'limit': maxo,
            'media_type': 'media_shares',
        }

        # AKILLI TOKEN SİSTEMİ: Aktif token al ve doğrula
        current_account = token_manager.get_active_token()
        if not current_account:
            return jsonify({"error": "Aktif token bulunamadı! Lütfen admin panelinden hesap ekleyin."})
        
        max_retries = len(token_manager.get_all_accounts())
        retry_count = 0
        response = None
        
        while retry_count < max_retries:
            try:
                # Şu anki token ile headers oluştur
                current_headers = {
                    'x-ig-app-locale': 'tr_TR',
                    'x-ig-device-locale': 'tr_TR',
                    'x-ig-mapped-locale': 'tr_TR',
                    'x-ig-device-id': '33337356-a663-4d42-9983-6a449cd6f963',
                    'x-ig-android-id': f'android-{current_account["android_id"]}',
                    'x-ig-timezone-offset': '10800',
                    'x-ig-nav-chain': 'MainFeedFragment:feed_timeline:1:cold_start:1717775982.957::',
                    'x-fb-connection-type': 'WIFI',
                    'x-ig-connection-type': 'WIFI',
                    'x-ig-capabilities': '3brTv10=',
                    'x-ig-app-id': '567067343352427',
                    'priority': 'u=3',
                    'user-agent': current_account['user_agent'],
                    'accept-language': 'tr-TR, en-US',
                    'authorization': current_account['token'],
                    'x-fb-http-engine': 'Liger',
                    'x-fb-client-ip': 'True',
                    'x-fb-server-cluster': 'True',
                }
                
                print(f"Token kullanılıyor: @{current_account['username']}")
                
                response = requests.get(
                    f'https://i.instagram.com/api/v1/direct_v2/threads/{grup_id}/media/',
                    params=params,
                    headers=current_headers,
                    timeout=15
                )
                
                # Başarılı istek
                if response.status_code == 200:
                    print(f"✓ Token başarılı: @{current_account['username']}")
                    break
                
                # Token geçersiz (401, 403, etc.)
                if response.status_code in [401, 403]:
                    print(f"✗ Token geçersiz: @{current_account['username']} - Sonraki token'a geçiliyor")
                    # Token'ı geçersiz olarak işaretle
                    token_manager.validate_token(current_account['id'])
                    
                    # Sonraki token'a geç
                    current_account = token_manager.get_next_valid_token(current_account['id'])
                    if not current_account:
                        return jsonify({"error": "Tüm tokenlar geçersiz! Lütfen admin panelinden tokenları yenileyin."})
                    
                    retry_count += 1
                    continue
                else:
                    # Diğer hatalar için tekrar dene
                    response.raise_for_status()
                    break
                    
            except requests.RequestException as e:
                print(f"İstek hatası: {e}")
                # Sonraki token'a geç
                current_account = token_manager.get_next_valid_token(current_account['id'])
                if not current_account:
                    return jsonify({"error": "İstek başarısız ve yedek token bulunamadı."})
                retry_count += 1
                continue
        
        if not response or response.status_code != 200:
            return jsonify({"error": "API isteği başarısız oldu", "details": "Tüm tokenlar denendi"})

        json_data = response.json()

        # API yanıtını kontrol et
        if not json_data:
            return jsonify({"error": "API'den boş yanıt alındı"})

        items = json_data.get('items', [])
        if not items:
            return jsonify({"error": "API'den medya öğeleri bulunamadı"})

        print(f"API'den {len(items)} öğe alındı")

        results = []

        for item in items:
            try:
                # Debug: Item yapısını kontrol et
                print(f"Item yapısı: {list(item.keys()) if isinstance(item, dict) else 'Not a dict'}")

                # Güvenli veri çıkarma - None kontrolü ile
                timestamp = item.get('timestamp')
                media = item.get('media', {})
                caption = media.get('caption') if media else None

                # Caption None ise boş dict kullan
                if caption is None:
                    caption = {}

                username = caption.get('user', {}).get('username') if caption and caption.get('user') else None
                profile_picture = caption.get('user', {}).get('profile_pic_url') if caption and caption.get('user') else None
                short_code = media.get('code') if media else None
                user_id_ = item.get('sender_id')
                original_user_id = caption.get('user', {}).get('pk') if caption and caption.get('user') else None

                timestamp = timestamp or "empty"
                username = username or "empty"
                profile_picture = profile_picture or "empty"
                short_code = short_code or "empty"
                user_id_ = user_id_ or "empty"
                original_user_id = original_user_id or "empty"

                # Timestamp güvenli kontrolü
                try:
                    if timestamp and timestamp != "empty":
                        timestamp_seconds = int(timestamp) / 1_000_000
                        item_date = datetime.fromtimestamp(timestamp_seconds)
                        item_date_tr = item_date + timedelta(hours=3)
                    else:
                        # Timestamp yoksa bugünün tarihini kullan
                        item_date_tr = datetime.now()
                except (ValueError, TypeError, OSError) as e:
                    print(f"Timestamp hatası: {e}, bugünün tarihi kullanılıyor")
                    item_date_tr = datetime.now()

                # ✅ AKILLI PROFIL SORGULAMA STRATEJİSİ:
                # - Kendi postunu paylaşıyorsa → Kullanıcı adı zaten var (API'den) ✅
                # - Başkasının postunu paylaşıyorsa → Sadece o zaman profil sorgula ⚠️
                # Bu sayede %80-90 daha az profil sorgusu yapılır!
                
                # Tarih kontrolu
                if item_date_tr.date() == datetime_obj.date():
                    # Kendi postunu mu paylaşıyor?
                    if user_id_ == original_user_id:
                        # ✅ Kendi postu - Kullanıcı adı zaten var!
                        sender_username = str(username)
                        sender_info = "(Kendi postunu paylaştı)"
                        
                        # Empty kullanıcıları filtrele
                        if sender_username != "empty":
                            results.append({
                                'timestamp': timestamp,
                                'username': str(username),  # Post sahibi
                                'profile_picture': str(profile_picture),
                                'short_code': short_code,
                                'item_date': item_date_tr,
                                'sender_username': sender_username,
                                'sender_info': sender_info
                            })
                    else:
                        # ⚠️ Başkasının postu - Profil sorgulamalıyız
                        try:
                            # Gruba atan kişinin kullanıcı adını öğren
                            sender_user_info = profili_sorgula(
                                str(user_id_),
                                current_account['token'],
                                user_agent=current_account.get('user_agent'),
                                ig_user_id=current_account.get('username')
                            )
                            
                            if sender_user_info and isinstance(sender_user_info, dict):
                                sender_username = sender_user_info.get('username', f'ID:{user_id_}')
                                sender_info = f"(@{sender_username} tarafından paylaşıldı)"
                                
                                # Empty kullanıcıları filtrele
                                if sender_username != "empty" and not sender_username.startswith('ID:'):
                                    results.append({
                                        'timestamp': timestamp,
                                        'username': str(username),  # Post sahibi
                                        'profile_picture': str(profile_picture),
                                        'short_code': short_code,
                                        'item_date': item_date_tr,
                                        'sender_username': sender_username,
                                        'sender_info': sender_info
                                    })
                            else:
                                # Profil sorgulanamadı - Listeye ekleme
                                print(f"Profil alınamadı, atlanıyor: {user_id_}")
                        except Exception as e:
                            # Hata durumunda da listeye ekleme
                            print(f"Profil sorgulama hatası, atlanıyor ({user_id_}): {e}")

            except Exception as e:
                print(f"Item işleme hatası: {e}")
                continue

        return render_template('sonuc.html', results=results, date_str=datetime_str)

    except requests.RequestException as e:
        return jsonify({"error": "API isteği başarısız", "details": str(e)})
    except Exception as e:
        return jsonify({"error": "Beklenmeyen bir hata oluştu", "details": str(e)})

@app.route('/profile_picture')
def profile_picture():
    url = request.args.get('url')
    try:
        response = requests.get(url)
        response.raise_for_status()
        return send_file(BytesIO(response.content), mimetype='image/jpeg')
    except requests.RequestException as e:
        return jsonify({"error": "Resim isteği başarısız", "details": str(e)})

@app.route('/token_al')
def ana_sayfa():
    return render_template('als.html')

@app.route('/giris_yaps', methods=['POST'])
def giris():
    """ESKİ TOKEN ALMA ENDPOINT - Token Manager kullanın!"""
    if request.method == 'POST':
        kullanici_adi = request.form['kullanici_adi']
        sifre = request.form['sifre']
        
        # Token manager ile ekle (otomatik olarak tokens.json'a kaydedilir)
        result = token_manager.add_account(kullanici_adi, sifre, auto_login=True)
        
        if result.get('success'):
            return jsonify({
                "message": "Giriş başarılı ve token eklendi!",
                "token": result['account']['token'],
                "android_id_yeni": result['account']['android_id'],
                "user_agent": result['account']['user_agent']
            })
        else:
            return jsonify({"error": result.get('error')}), 400

# ==================== ADMIN PANEL ROTALARI ====================

@app.route('/admin')
def admin_panel():
    """Admin panel - token yönetimi (şifre korumalı)"""
    # Session kontrolü
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    
    accounts = token_manager.get_all_accounts()
    
    active_count = sum(1 for acc in accounts if acc.get('is_active'))
    valid_count = sum(1 for acc in accounts if acc.get('is_valid'))
    invalid_count = sum(1 for acc in accounts if not acc.get('is_valid'))
    
    return render_template('admin.html', 
                         accounts=accounts,
                         active_count=active_count,
                         valid_count=valid_count,
                         invalid_count=invalid_count)

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    """Admin giriş sayfası"""
    if request.method == 'POST':
        password = request.form.get('password')
        if password == 'seho':
            session['admin_logged_in'] = True
            return redirect(url_for('admin_panel'))
        else:
            return render_template('admin_login.html', error='Yanlış şifre!')
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    """Admin çıkış"""
    session.pop('admin_logged_in', None)
    return redirect(url_for('index'))

@app.route('/admin/token/add', methods=['POST'])
def admin_add_token():
    """Yeni token ekle (otomatik login)"""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return jsonify({"success": False, "error": "Kullanıcı adı ve şifre gerekli"})
        
        result = token_manager.add_account(username, password, auto_login=True)
        return jsonify(result)
    
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/admin/token/add-manual', methods=['POST'])
def admin_add_manual_token():
    """Manuel token bilgileri ile hesap ekle"""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        token = data.get('token')
        android_id = data.get('android_id')
        user_agent = data.get('user_agent')
        
        if not all([username, password, token, android_id, user_agent]):
            return jsonify({"success": False, "error": "Tüm alanlar gerekli"})
        
        result = token_manager.add_manual_account(username, password, token, android_id, user_agent)
        return jsonify(result)
    
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/admin/token/update/<int:account_id>', methods=['POST'])
def admin_update_token(account_id):
    """Hesap bilgilerini güncelle"""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        token = data.get('token')
        android_id = data.get('android_id')
        user_agent = data.get('user_agent')
        
        if not all([username, password, token, android_id, user_agent]):
            return jsonify({"success": False, "error": "Tüm alanlar gerekli"})
        
        result = token_manager.update_account(account_id, username, password, token, android_id, user_agent)
        return jsonify(result)
    
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/admin/token/toggle/<int:account_id>', methods=['POST'])
def admin_toggle_token(account_id):
    """Token'ı aktif/pasif yap"""
    result = token_manager.toggle_active(account_id)
    return jsonify(result)

@app.route('/admin/token/validate/<int:account_id>', methods=['POST'])
def admin_validate_token(account_id):
    """Token'ı doğrula"""
    result = token_manager.validate_token(account_id)
    return jsonify(result)

@app.route('/admin/token/refresh/<int:account_id>', methods=['POST'])
def admin_refresh_token(account_id):
    """Token'ı yenile"""
    result = token_manager.refresh_token(account_id)
    return jsonify(result)

@app.route('/admin/token/delete/<int:account_id>', methods=['POST'])
def admin_delete_token(account_id):
    """Token'ı sil"""
    result = token_manager.delete_account(account_id)
    return jsonify(result)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=9000, debug=True)
