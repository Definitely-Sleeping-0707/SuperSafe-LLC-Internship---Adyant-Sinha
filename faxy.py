# app.py
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import os
import webbrowser
from threading import Timer
from io import BytesIO
from Crypto.Cipher import AES
from mlkem.ml_kem import ML_KEM
import bcrypt 

app = Flask(__name__)
CORS(app)

ml_kem = ML_KEM()
users_db = {}
encrypted_vault = {}

@app.route('/')
def index():
    """Serves your frontend interface automatically at http://127.0.0.1:5000/"""
    return send_file('Faxy_project_v2.html')

@app.route('/faxy_bg.png')
def serve_background():
    """Serves the background image asset."""
    return send_file('faxy_bg.png')

@app.route('/api/register', methods=['POST'])
def register_user():
    data = request.json
    user_id = data.get('id')
    username = data.get('name')
    password = data.get('password')
    
    if not user_id or not username or not password:
        return jsonify({"error": "Missing ID, Username, or Password"}), 400
        
    if user_id in users_db:
        return jsonify({"status": "error", "message": "That ID is already in use."}), 400
        
    # Generate a unique salt and hash the password
    salt = bcrypt.gensalt()
    password_hash = bcrypt.hashpw(password.encode('utf-8'), salt)
        
    ek, dk = ml_kem.key_gen()
    
    # Save the hash to the mock database
    users_db[user_id] = {
        "name": username, 
        "public_key": ek.hex(), 
        "private_key": dk.hex(),
        "password_hash": password_hash
    }
    
    print(f"\n[⚠️ QUANTUM KEY GEN] Generated CRYSTALS-Kyber key pair & stored bcrypt hash for: {username}")
    return jsonify({"status": "success"})

@app.route('/api/login', methods=['POST'])
def login_user():
    data = request.json
    user_id = data.get('id')
    password = data.get('password')
    
    if not user_id or not password:
        return jsonify({"error": "Missing ID or Password"}), 400
        
    user = users_db.get(user_id)
    if not user:
        return jsonify({"status": "error", "message": "User not found"}), 401
        
    # Verify the provided password against the stored bcrypt hash
    if bcrypt.checkpw(password.encode('utf-8'), user['password_hash']):
        print(f"\n[🔓 AUTH SUCCESS] User {user['name']} successfully logged in.")
        return jsonify({"status": "success", "name": user['name']})
    else:
        print(f"\n[🚫 AUTH FAILED] Invalid password attempt for {user_id}.")
        return jsonify({"status": "error", "message": "Invalid password"}), 401

@app.route('/api/send', methods=['POST'])
def encrypt_and_send():
    # Accept multiple files from the frontend
    files = request.files.getlist('files')
    
    # Fallback in case a single file is sent under the 'file' key
    if not files and 'file' in request.files:
        files = [request.files['file']]
        
    if not files:
        return jsonify({"message": "No file was provided for transfer."}), 400
        
    recipient_id = request.form.get('recipient_id')
    
    if recipient_id in users_db:
        ek = bytes.fromhex(users_db[recipient_id]['public_key'])
    else:
        ek, _ = ml_kem.key_gen()
        
    if recipient_id not in encrypted_vault:
        encrypted_vault[recipient_id] = []
        
    print("\n" + "="*60)
    print("[🔒 POST-QUANTUM CRYPTO LOG]")
    print(f"🛡️ KEM Algorithm:  CRYSTALS-Kyber (ML-KEM-768)")
    print(f"⚡ Symmetric Cipher: AES-256-GCM (Using Kyber Shared Secret)")
    
    # Loop through and individually encrypt all files in the batch
    for file in files:
        file_bytes = file.read()
        
        shared_secret, kyber_ciphertext = ml_kem.encaps(ek)
        
        cipher = AES.new(shared_secret[:32], AES.MODE_GCM)
        ciphertext_bytes, tag = cipher.encrypt_and_digest(file_bytes)
        
        encrypted_vault[recipient_id].append({
            "filename": file.filename,
            "kyber_ciphertext": kyber_ciphertext.hex(),
            "ciphertext": ciphertext_bytes.hex(),
            "nonce": cipher.nonce.hex(),  
            "tag": tag.hex()              
        })
        
        print(f"📦 Encrypted File: {file.filename} ({len(file_bytes)} bytes)")
        print(f"🔑 Kyber Ciphertext: {kyber_ciphertext.hex()[:30]}...")
    
    print(f"💾 Saved {len(files)} file(s) to Vault for recipient: {recipient_id}")
    print("="*60 + "\n")
    
    return jsonify({"status": "success"})

def launch_browser():
    webbrowser.open_new("http://127.0.0.1:5000/")

if __name__ == '__main__':
    print("\n--- Booting Faxy PQC Engine ---")
    Timer(1.5, launch_browser).start()
    app.run(debug=True, port=5000, use_reloader=False)