# Cloud-Based File Storage System (VCC)

This project is a lightweight cloud-like file storage web app intended to run on an Ubuntu Server inside a virtual machine (VirtualBox / VMware).

Quick start (development):

1. Create a Python venv and install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Run the app:

```bash
python app.py
```

3. Open http://localhost:5000 in your browser. The first signup becomes `admin`.

Shareable links: users can mark files as shared and get a public link. Admins can manage users and files from the Admin console.

Replace `SECRET_KEY` inside `app.py` with a secure random value before exposing the app to networks.

Deployment on Ubuntu VM (high level):

- Create a VM with Ubuntu Server (20.04+), install Python 3, pip.
- Transfer project files into the VM (scp, shared folder, or git).
- Create venv, install requirements, and run `python app.py` or use `gunicorn` + `systemd` for production.

Security notes: replace `SECRET_KEY` with a secure value and consider HTTPS and additional hardening for production.
