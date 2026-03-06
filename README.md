# Student Course Registration System 2026

A professional full-stack web application for student course registration built with Python Flask backend and modern HTML/JavaScript frontend.

## Features

- **User Authentication**: Secure login and registration system
- **Role-based Access**: Admin and Student roles
- **Course Management**: Browse, create, and manage courses (Admin)
- **Course Enrollment**: Students can enroll/drop courses
- **Dashboard**: Role-specific dashboards with statistics
- **Modern UI**: Beautiful, responsive design with Bootstrap 5

## Tech Stack

- **Backend**: Python Flask
- **Database**: SQLite (no setup required)
- **Frontend**: HTML5, CSS3, JavaScript + jQuery
- **UI Framework**: Bootstrap 5
- **Icons**: Bootstrap Icons

## Quick Start (Windows)

### Option 1: Double-click to Run

Simply double-click `run.bat` - it will automatically install dependencies and start the server!

### Option 2: Manual Start

```bash
pip install -r requirements.txt
python app.py
```

The server will start on `http://localhost:5000`

### Opening the Application

Open your browser and go to: **http://localhost:5000**

## Default Login Credentials

| Role   | Email              | Password   |
|--------|--------------------|------------|
| Admin  | admin@example.com | admin123   |

Students can register through the registration form.

## Project Structure

```
StudentCourseRegistration/
├── app.py                 # Flask backend application
├── requirements.txt       # Python dependencies
├── database.db           # SQLite database (auto-created)
├── public/
│   └── index.html        # Main frontend application
├── app/                  # PHP backend (legacy)
├── database.sql          # MySQL schema (legacy)
└── README.md
```

## API Endpoints

### Authentication
- `POST /auth/login` - User login
- `POST /auth/register` - User registration
- `POST /auth/logout` - User logout
- `GET /auth/me` - Get current user
- `GET /auth/students` - Get all students (Admin)

### Courses
- `GET /courses/list` - Get all courses
- `GET /courses/available` - Get available courses
- `GET /courses/view?id={id}` - Get course details
- `POST /courses/create` - Create course (Admin)
- `POST /courses/delete` - Delete course (Admin)

### Enrollment
- `POST /enrollment/enroll` - Enroll in course
- `POST /enrollment/drop` - Drop course
- `GET /enrollment/my` - Get my enrollments
- `GET /enrollment/credits` - Get total credits

### Statistics
- `GET /stats/overview` - Get system statistics (Admin)

## Running on Different Ports

To run on a different port:

```bash
set PORT=8080
python app.py
```

## Deploy Frontend on Netlify (Public Access)

Netlify hosts the frontend. Your Flask backend must be deployed separately (for example on Render or Railway), then Netlify proxies API calls to it.

1. Deploy backend first and copy its public URL  
   Example: `https://student-course-registration-api.onrender.com`
2. Open `netlify.toml` and replace every `https://YOUR-BACKEND-URL` with your real backend URL.
3. Push this project to GitHub.
4. In Netlify: **Add new site -> Import from Git** and choose this repo.
5. Netlify build settings:
   - Build command: *(leave empty)*
   - Publish directory: `public`
6. Click **Deploy site**.

After deploy, everyone can open your Netlify URL and use the app.

### If You Upload Folder Manually to Netlify

If you deploy by drag-and-drop, upload the `public` folder contents and update `public/_redirects` so `https://YOUR-BACKEND-URL` is your real backend URL.

## Backend Deploy (Render Quick Steps)

1. Push this repo to GitHub.
2. In Render: **New + -> Web Service -> Connect repo**.
3. Render settings:
   - Runtime: `Python 3`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4`
4. Set environment variables:
   - `SECRET_KEY` = random long string
   - `FLASK_DEBUG` = `false`
   - `SESSION_COOKIE_SECURE` = `true`
   - `SESSION_COOKIE_SAMESITE` = `Lax`
   - `CORS_ORIGINS` = `https://your-netlify-site.netlify.app`
5. Deploy and verify: `https://your-backend-url/health` returns JSON.

## Backend Production Environment Variables

Set these on your backend host:

- `SECRET_KEY` = a long random secret
- `PORT` = platform provided port (usually automatic)
- `FLASK_DEBUG` = `false`
- `SESSION_COOKIE_SECURE` = `true`
- `SESSION_COOKIE_SAMESITE` = `Lax`
- `CORS_ORIGINS` = your Netlify domain (e.g. `https://your-site.netlify.app`)

## License

This project is open-source and available for educational purposes.

