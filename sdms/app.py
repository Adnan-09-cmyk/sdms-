import os
import uuid
import base64
from flask import Flask, render_template, request, session, redirect, url_for, jsonify, send_file
from models import db, User, File, FileAccess
import crypto_utils
import io

app = Flask(__name__)
app.config['SECRET_KEY'] = 'sdms_super_secret_key_2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///sdms.db'
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
db.init_app(app)

with app.app_context():
    db.create_all()

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        return render_template('register.html')
        
    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    if User.query.filter_by(username=username).first():
        return jsonify({'success': False, 'message': 'Username already exists'}), 400
        
    pub_key, priv_key = crypto_utils.generate_rsa_keypair()
    pw_hash = crypto_utils.hash_password(password)
    
    user = User(username=username, password_hash=pw_hash, public_key=pub_key, private_key=priv_key)
    db.session.add(user)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Registration successful'})

@app.route('/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    user = User.query.filter_by(username=username).first()
    if user and user.password_hash == crypto_utils.hash_password(password):
        session['user_id'] = user.id
        session['username'] = user.username
        return jsonify({'success': True})
        
    return jsonify({'success': False, 'message': 'Invalid credentials'}), 401

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('index.html', username=session['username'])

@app.route('/api/files')
def get_files():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    user_id = session['user_id']
    my_files = File.query.filter_by(owner_id=user_id).all()
    
    shared_accesses = FileAccess.query.filter_by(user_id=user_id).all()
    shared_files = [acc.file for acc in shared_accesses if acc.file.owner_id != user_id]
    
    return jsonify({
        'my_files': [{'id': f.id, 'filename': f.filename, 'hash': f.file_hash, 'date': f.upload_date.strftime("%Y-%m-%d %H:%M")} for f in my_files],
        'shared_files': [{'id': f.id, 'filename': f.filename, 'owner': f.owner.username, 'date': f.upload_date.strftime("%Y-%m-%d %H:%M")} for f in shared_files]
    })

@app.route('/api/upload', methods=['POST'])
def upload_file():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
        
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
        
    user = User.query.get(session['user_id'])
    file_data = file.read()
    
    original_hash = crypto_utils.get_file_hash(file_data)
    encrypted_data, aes_key, iv = crypto_utils.encrypt_file_data(file_data)
    encrypted_aes_key = crypto_utils.encrypt_aes_key_with_rsa(aes_key, user.public_key)
    
    storage_filename = str(uuid.uuid4()) + '.enc'
    storage_path = os.path.join(app.config['UPLOAD_FOLDER'], storage_filename)
    with open(storage_path, 'wb') as f:
        f.write(encrypted_data)
        
    new_file = File(filename=file.filename, storage_filename=storage_filename, file_hash=original_hash, owner_id=user.id)
    db.session.add(new_file)
    db.session.flush()
    
    access = FileAccess(
        file_id=new_file.id,
        user_id=user.id,
        encrypted_aes_key=base64.b64encode(encrypted_aes_key).decode('utf-8'),
        iv=base64.b64encode(iv).decode('utf-8')
    )
    db.session.add(access)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'File uploaded and encrypted securely'})

@app.route('/api/download/<int:file_id>')
def download_file(file_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    user = User.query.get(session['user_id'])
    access = FileAccess.query.filter_by(file_id=file_id, user_id=user.id).first()
    
    if not access:
        return jsonify({'error': 'Access denied'}), 403
        
    file = File.query.get(file_id)
    storage_path = os.path.join(app.config['UPLOAD_FOLDER'], file.storage_filename)
    
    with open(storage_path, 'rb') as f:
        encrypted_data = f.read()
        
    encrypted_aes_key = base64.b64decode(access.encrypted_aes_key)
    aes_key = crypto_utils.decrypt_aes_key_with_rsa(encrypted_aes_key, user.private_key)
    
    iv = base64.b64decode(access.iv)
    decrypted_data = crypto_utils.decrypt_file_data(encrypted_data, aes_key, iv)
    
    current_hash = crypto_utils.get_file_hash(decrypted_data)
    if current_hash != file.file_hash:
        return "Integrity check failed! The file may have been tampered with.", 400
        
    return send_file(
        io.BytesIO(decrypted_data),
        download_name=file.filename,
        as_attachment=True
    )

@app.route('/api/users')
def get_users():
    if 'user_id' not in session:
        return jsonify([])
    users = User.query.filter(User.id != session['user_id']).all()
    return jsonify([{'id': u.id, 'username': u.username} for u in users])

@app.route('/api/share', methods=['POST'])
def share_file():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    data = request.json
    file_id = data.get('file_id')
    target_user_id = data.get('user_id')
    
    user = User.query.get(session['user_id'])
    file = File.query.get(file_id)
    
    if not file or file.owner_id != user.id:
        return jsonify({'error': 'You do not own this file'}), 403
        
    target_user = User.query.get(target_user_id)
    if not target_user:
        return jsonify({'error': 'Target user not found'}), 404
        
    if FileAccess.query.filter_by(file_id=file_id, user_id=target_user.id).first():
        return jsonify({'error': 'File already shared with this user'}), 400
        
    owner_access = FileAccess.query.filter_by(file_id=file_id, user_id=user.id).first()
    
    encrypted_aes_key = base64.b64decode(owner_access.encrypted_aes_key)
    aes_key = crypto_utils.decrypt_aes_key_with_rsa(encrypted_aes_key, user.private_key)
    
    new_encrypted_aes_key = crypto_utils.encrypt_aes_key_with_rsa(aes_key, target_user.public_key)
    
    new_access = FileAccess(
        file_id=file_id,
        user_id=target_user.id,
        encrypted_aes_key=base64.b64encode(new_encrypted_aes_key).decode('utf-8'),
        iv=owner_access.iv
    )
    db.session.add(new_access)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'File shared securely'})

if __name__ == '__main__':
    app.run(debug=False)
