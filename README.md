# 🚀 DevBuild — Developer Social Platform

> Where developers build, share & grow together!

## ✨ Features
- 📧 Email-only signup with unique @username IDs
- 🔍 Live username availability checker with suggestions
- 🏠 Personalized project feed
- 🔎 Explore & search projects/users
- ❤️ Like, 💬 Comment, 🔖 Save projects
- 🤝 Tech Buds system (follow/unfollow)
- 🔔 Real-time notifications
- 👤 Full profile pages with tabs
- 📁 Upload projects with images & GitHub links
- 🌗 Dark / Light mode toggle
- 📱 Bottom navigation bar (Instagram-style)

## 🛠️ Tech Stack
- **Backend:** Python + Flask
- **Database:** SQLite (no setup needed!)
- **Frontend:** HTML + CSS + JavaScript
- **Auth:** Email + password (hashed with Werkzeug)

## ⚡ Quick Setup

### 1. Install dependencies
```bash
pip install flask werkzeug
```

### 2. Run the app
```bash
cd devbuild
python app.py
```

### 3. Open in browser
```
http://localhost:5000
```

## 📁 Project Structure
```
devbuild/
├── app.py                  # Main Flask app
├── devbuild.db             # SQLite database (auto-created)
├── requirements.txt
├── static/
│   └── uploads/            # Uploaded images
└── templates/
    ├── base.html           # Base layout
    ├── login.html          # Login page
    ├── signup.html         # Signup with live ID checker
    ├── home.html           # Feed
    ├── explore.html        # Search & discover
    ├── upload.html         # Post a project
    ├── profile.html        # User profile
    ├── edit_profile.html   # Edit profile
    ├── notifications.html  # Notifications
    └── project_detail.html # Full project view
```

## 🎯 ID Rules
- Only letters (a-z, A-Z), numbers (0-9), dot (.), underscore (_), hyphen (-)
- No spaces or special characters
- Must be unique — shows suggestions if taken

## 👨‍💻 Built with Python + Flask
This is a mini project demonstrating:
- Flask routing & templating
- SQLite database with relationships
- Password hashing & session management
- REST API endpoints (like, comment, follow)
- Real-time username validation
- File uploads
- Responsive UI with dark/light mode
