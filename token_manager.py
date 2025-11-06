#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Token Manager - Çoklu Instagram hesap ve token yönetimi
"""

import json
import os
from datetime import datetime
import requests
from log_in import giris_yap

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TOKENS_FILE = os.path.join(BASE_DIR, 'tokens.json')

class TokenManager:
    def __init__(self):
        self.tokens_file = TOKENS_FILE
        self.tokens = self.load_tokens()
    
    def reload(self):
        """Dosyadan anlık tekrar yükle (PythonAnywhere için kritik!)"""
        self.tokens = self.load_tokens()
        return self.tokens
    
    def load_tokens(self):
        """tokens.json dosyasını yükle"""
        if not os.path.exists(self.tokens_file):
            # İlk kurulum - boş yapı oluştur
            initial_data = {"accounts": []}
            self.save_tokens(initial_data)
            return initial_data
        
        try:
            with open(self.tokens_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return {"accounts": []}
    
    def save_tokens(self, data=None):
        """tokens.json dosyasına kaydet"""
        if data is None:
            data = self.tokens
        
        with open(self.tokens_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def add_account(self, username, password, auto_login=True):
        """Yeni hesap ekle ve login yap"""
        try:
            if auto_login:
                # Instagram'a giriş yap
                token, android_id, user_agent = giris_yap(username, password)
                
                if not token:
                    return {"success": False, "error": "Token alınamadı"}
            else:
                # Manuel ekleme - boş token
                token = None
                android_id = ""
                user_agent = ""
            
            # Hesap zaten var mı kontrol et
            for account in self.tokens["accounts"]:
                if account["username"] == username:
                    # Varsa güncelle
                    account["password"] = password
                    if token:
                        account["token"] = token
                        account["android_id"] = android_id
                        account["user_agent"] = user_agent
                    account["login_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    account["last_check"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    account["is_active"] = True
                    account["is_valid"] = True if token else False
                    self.save_tokens()
                    return {"success": True, "message": "Hesap güncellendi", "account": account}
            
            # Yeni hesap ekle
            new_account = {
                "id": len(self.tokens["accounts"]) + 1,
                "username": username,
                "password": password,
                "token": token,
                "android_id": android_id,
                "user_agent": user_agent,
                "login_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "last_check": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "is_active": True if token else False,
                "is_valid": True if token else False
            }
            
            self.tokens["accounts"].append(new_account)
            self.save_tokens()
            
            return {"success": True, "message": "Hesap başarıyla eklendi", "account": new_account}
        
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def add_manual_account(self, username, password, token, android_id, user_agent):
        """Manuel token bilgileri ile hesap ekle"""
        try:
            # Hesap zaten var mı kontrol et
            for account in self.tokens["accounts"]:
                if account["username"] == username:
                    # Varsa güncelle
                    account["password"] = password
                    account["token"] = token
                    account["android_id"] = android_id
                    account["user_agent"] = user_agent
                    account["login_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    account["last_check"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    account["is_active"] = True
                    account["is_valid"] = True
                    self.save_tokens()
                    return {"success": True, "message": "Hesap güncellendi", "account": account}
            
            # Yeni hesap ekle
            new_account = {
                "id": len(self.tokens["accounts"]) + 1,
                "username": username,
                "password": password,
                "token": token,
                "android_id": android_id,
                "user_agent": user_agent,
                "login_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "last_check": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "is_active": True,
                "is_valid": True
            }
            
            self.tokens["accounts"].append(new_account)
            self.save_tokens()
            
            return {"success": True, "message": "Hesap başarıyla eklendi", "account": new_account}
        
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def update_account(self, account_id, username, password, token, android_id, user_agent):
        """Hesap bilgilerini güncelle"""
        try:
            for account in self.tokens["accounts"]:
                if account["id"] == account_id:
                    account["username"] = username
                    account["password"] = password
                    account["token"] = token
                    account["android_id"] = android_id
                    account["user_agent"] = user_agent
                    account["last_check"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    self.save_tokens()
                    return {"success": True, "message": "Hesap güncellendi", "account": account}
            
            return {"success": False, "error": "Hesap bulunamadı"}
        
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_active_token(self):
        """Aktif ve geçerli ilk token'ı döndür (anlık reload)"""
        # Her istekte dosyadan güncel veriyi oku
        self.reload()
        
        for account in self.tokens["accounts"]:
            if account.get("is_active") and account.get("is_valid"):
                return account
        return None
    
    def get_all_accounts(self):
        """Tüm hesapları döndür (anlık reload)"""
        # Her istekte dosyadan güncel veriyi oku
        self.reload()
        return self.tokens.get("accounts", [])
    
    def get_account_by_id(self, account_id):
        """ID'ye göre hesap getir (anlık reload)"""
        # Her istekte dosyadan güncel veriyi oku
        self.reload()
        
        for account in self.tokens["accounts"]:
            if account["id"] == account_id:
                return account
        return None
    
    def toggle_active(self, account_id):
        """Hesabı aktif/pasif yap"""
        for account in self.tokens["accounts"]:
            if account["id"] == account_id:
                account["is_active"] = not account.get("is_active", False)
                self.save_tokens()
                return {"success": True, "is_active": account["is_active"]}
        return {"success": False, "error": "Hesap bulunamadı"}
    
    def delete_account(self, account_id):
        """Hesabı sil"""
        initial_count = len(self.tokens["accounts"])
        self.tokens["accounts"] = [acc for acc in self.tokens["accounts"] if acc["id"] != account_id]
        
        if len(self.tokens["accounts"]) < initial_count:
            self.save_tokens()
            return {"success": True, "message": "Hesap silindi"}
        return {"success": False, "error": "Hesap bulunamadı"}
    
    def validate_token(self, account_id):
        """Token'ın geçerli olup olmadığını kontrol et"""
        account = self.get_account_by_id(account_id)
        if not account:
            return {"success": False, "error": "Hesap bulunamadı"}
        
        try:
            # Instagram API'ye basit bir test isteği
            headers = {
                'authorization': account["token"],
                'user-agent': account["user_agent"],
                'x-ig-app-id': '567067343352427',
            }
            
            response = requests.get(
                'https://i.instagram.com/api/v1/users/web_profile_info/?username=instagram',
                headers=headers,
                timeout=10
            )
            
            is_valid = response.status_code == 200
            
            # Durumu güncelle
            for acc in self.tokens["accounts"]:
                if acc["id"] == account_id:
                    acc["is_valid"] = is_valid
                    acc["last_check"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    break
            
            self.save_tokens()
            
            return {
                "success": True,
                "is_valid": is_valid,
                "status_code": response.status_code
            }
        
        except Exception as e:
            # Hata durumunda geçersiz işaretle
            for acc in self.tokens["accounts"]:
                if acc["id"] == account_id:
                    acc["is_valid"] = False
                    acc["last_check"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    break
            self.save_tokens()
            
            return {"success": False, "error": str(e), "is_valid": False}
    
    def refresh_token(self, account_id):
        """Token'ı yenile (yeniden login)"""
        account = self.get_account_by_id(account_id)
        if not account:
            return {"success": False, "error": "Hesap bulunamadı"}
        
        try:
            token, android_id, user_agent = giris_yap(
                account["username"],
                account["password"]
            )
            
            if not token:
                return {"success": False, "error": "Token yenilenemedi"}
            
            # Token'ı güncelle
            for acc in self.tokens["accounts"]:
                if acc["id"] == account_id:
                    acc["token"] = token
                    acc["android_id"] = android_id
                    acc["user_agent"] = user_agent
                    acc["login_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    acc["last_check"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    acc["is_valid"] = True
                    break
            
            self.save_tokens()
            
            return {"success": True, "message": "Token yenilendi", "token": token}
        
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_next_valid_token(self, current_account_id=None):
        """
        Sıradaki geçerli ve aktif token'ı döndür.
        Eğer current_account_id verilirse, ondan sonrakini döndür.
        """
        # Her istekte dosyadan güncel veriyi oku
        self.reload()
        
        accounts = self.tokens.get("accounts", [])
        
        if not accounts:
            return None
        
        # Eğer current_account_id verilmişse, ondan sonrakini bul
        start_index = 0
        if current_account_id:
            for i, acc in enumerate(accounts):
                if acc["id"] == current_account_id:
                    start_index = i + 1
                    break
        
        # Sırayla kontrol et (döngüsel)
        for i in range(len(accounts)):
            index = (start_index + i) % len(accounts)
            account = accounts[index]
            
            if account.get("is_active") and account.get("is_valid"):
                return account
        
        return None

# Global instance
token_manager = TokenManager()
