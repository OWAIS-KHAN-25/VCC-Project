from flask import Flask, render_template, request, redirect, url_for, flash, send_file, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from datetime import datetime
import secrets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config['SECRET_KEY'] = 'replace-with-a-secure-secret'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'instance', 'app.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

os.makedirs(os.path.join(BASE_DIR, 'instance'), exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(20), default='user')

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class File(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(260), nullable=False)
    stored_name = db.Column(db.String(260), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    owner = db.relationship('User', backref='files')
    category = db.Column(db.String(80), nullable=True)
    shared = db.Column(db.Boolean, default=False)
    share_token = db.Column(db.String(128), nullable=True, unique=True)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


with app.app_context():
    db.create_all()


@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        if User.query.filter((User.username==username)|(User.email==email)).first():
            flash('Username or email already exists')
            return redirect(url_for('signup'))
        role = 'admin' if User.query.count() == 0 else 'user'
        user = User(username=username, email=email, password_hash=generate_password_hash(password), role=role)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        return redirect(url_for('dashboard'))
    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form['identifier']
        password = request.form['password']
        user = User.query.filter((User.username==identifier)|(User.email==identifier)).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid credentials')
        return redirect(url_for('login'))
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'admin':
        files = File.query.order_by(File.uploaded_at.desc()).all()
    else:
        files = File.query.filter_by(owner_id=current_user.id).order_by(File.uploaded_at.desc()).all()
    return render_template('dashboard.html', files=files)


@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        f = request.files.get('file')
        category = request.form.get('category')
        shared = bool(request.form.get('shared'))
        if not f:
            flash('No file provided')
            return redirect(url_for('upload'))
        filename = secure_filename(f.filename)
        stored_name = f"{datetime.utcnow().timestamp()}_{filename}"
        path = os.path.join(app.config['UPLOAD_FOLDER'], stored_name)
        f.save(path)
        file_rec = File(filename=filename, stored_name=stored_name, owner_id=current_user.id, category=category, shared=shared)
        db.session.add(file_rec)
        db.session.commit()
        flash('Uploaded')
        return redirect(url_for('dashboard'))
    return render_template('upload.html')


@app.route('/download/<int:file_id>')
@login_required
def download(file_id):
    file_rec = File.query.get_or_404(file_id)
    if file_rec.owner_id != current_user.id and current_user.role != 'admin' and not file_rec.shared:
        abort(403)
    path = os.path.join(app.config['UPLOAD_FOLDER'], file_rec.stored_name)
    if not os.path.exists(path):
        abort(404)
    return send_file(path, as_attachment=True, download_name=file_rec.filename)


@app.route('/share/<int:file_id>', methods=['POST'])
@login_required
def toggle_share(file_id):
    file_rec = File.query.get_or_404(file_id)
    if file_rec.owner_id != current_user.id and current_user.role != 'admin':
        abort(403)
    # toggle
    if file_rec.shared:
        file_rec.shared = False
        file_rec.share_token = None
    else:
        file_rec.shared = True
        file_rec.share_token = secrets.token_urlsafe(16)
    db.session.commit()
    return redirect(url_for('dashboard'))


@app.route('/s/<token>')
def public_download(token):
    file_rec = File.query.filter_by(share_token=token, shared=True).first_or_404()
    path = os.path.join(app.config['UPLOAD_FOLDER'], file_rec.stored_name)
    if not os.path.exists(path):
        abort(404)
    return send_file(path, as_attachment=True, download_name=file_rec.filename)


@app.route('/delete/<int:file_id>', methods=['POST'])
@login_required
def delete_file(file_id):
    file_rec = File.query.get_or_404(file_id)
    if file_rec.owner_id != current_user.id and current_user.role != 'admin':
        abort(403)
    path = os.path.join(app.config['UPLOAD_FOLDER'], file_rec.stored_name)
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass
    db.session.delete(file_rec)
    db.session.commit()
    flash('Deleted')
    return redirect(url_for('dashboard'))


@app.route('/admin')
@login_required
def admin():
    if current_user.role != 'admin':
        abort(403)
    users = User.query.order_by(User.id).all()
    files = File.query.order_by(File.uploaded_at.desc()).all()
    return render_template('admin.html', users=users, files=files)


@app.route('/admin/user/<int:user_id>/role', methods=['POST'])
@login_required
def change_role(user_id):
    if current_user.role != 'admin':
        abort(403)
    user = User.query.get_or_404(user_id)
    new_role = request.form.get('role')
    if new_role in ('admin', 'user'):
        user.role = new_role
        db.session.commit()
    return redirect(url_for('admin'))


@app.route('/admin/user/<int:user_id>/delete', methods=['POST'])
@login_required
def delete_user(user_id):
    if current_user.role != 'admin':
        abort(403)
    user = User.query.get_or_404(user_id)
    # prevent deleting last admin or self
    if user.id == current_user.id:
        flash('Cannot delete yourself')
        return redirect(url_for('admin'))
    # remove user's files from disk
    for f in list(user.files):
        path = os.path.join(app.config['UPLOAD_FOLDER'], f.stored_name)
        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception:
            pass
        db.session.delete(f)
    db.session.delete(user)
    db.session.commit()
    return redirect(url_for('admin'))


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
