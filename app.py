"""
Student Course Registration System - Flask Backend
A professional REST API for student course registration
"""

from flask import Flask, request, jsonify, session, send_from_directory
from flask_cors import CORS
import sqlite3
import os
from functools import wraps
from datetime import datetime
import hashlib


def env_bool(name, default=False):
    """Parse boolean values from environment variables."""
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


def get_cors_origins():
    """Get allowed CORS origins from env."""
    origins = os.getenv('CORS_ORIGINS', 'http://localhost:5000,http://127.0.0.1:5000').strip()
    if origins == '*':
        return '*'
    return [origin.strip() for origin in origins.split(',') if origin.strip()]


app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'course_registration_secret_key_2026')

# Enable CORS for all routes with credentials support
CORS(
    app,
    supports_credentials=True,
    origins=get_cors_origins(),
    allow_headers=['Content-Type'],
    expose_headers=['Content-Type']
)

# Configure session cookies
app.config['SESSION_COOKIE_SAMESITE'] = os.getenv('SESSION_COOKIE_SAMESITE', 'Lax')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SECURE'] = env_bool('SESSION_COOKIE_SECURE', False)

# Database path
DB_PATH = os.path.join(os.path.dirname(__file__), 'database.db')


def get_db_connection():
    """Get database connection"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    """Initialize database with tables and sample data"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(255) NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            password VARCHAR(255) NOT NULL,
            role VARCHAR(50) DEFAULT 'student',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create courses table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code VARCHAR(50) UNIQUE NOT NULL,
            name VARCHAR(255) NOT NULL,
            description TEXT,
            credits INTEGER DEFAULT 3,
            instructor VARCHAR(255),
            year VARCHAR(50),
            term VARCHAR(50),
            semester VARCHAR(50),
            schedule VARCHAR(100),
            location VARCHAR(100),
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
# Create enrollments table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS enrollments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            enrolled_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            status VARCHAR(50) DEFAULT 'pending',
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (course_id) REFERENCES courses(id),
            UNIQUE(user_id, course_id)
        )
    ''')
    
    # Create notifications table for admin alerts
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            type VARCHAR(50) DEFAULT 'info',
            is_read BOOLEAN DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    
    # Check if admin exists
    cursor.execute("SELECT id FROM users WHERE email = 'admin@example.com'")
    if not cursor.fetchone():
        # Insert default admin
        admin_password = hashlib.sha256('admin123'.encode()).hexdigest()
        cursor.execute(
            "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
            ('Administrator', 'admin@example.com', admin_password, 'admin')
        )
    
    conn.commit()
    conn.close()


def ensure_database_ready():
    """Ensure DB exists when app is imported by a WSGI server."""
    init_database()


# Ensure database tables/default admin exist for both `python app.py` and gunicorn.
ensure_database_ready()


def login_required(f):
    """Decorator for routes that require authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'success': False, 'message': 'Authentication required'}), 401
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Decorator for routes that require admin role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'success': False, 'message': 'Authentication required'}), 401
        if session.get('role') != 'admin':
            return jsonify({'success': False, 'message': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated_function


def create_admin_notifications(cursor, message, notification_type='info'):
    """Create the same notification for all admin users."""
    cursor.execute("SELECT id FROM users WHERE role = 'admin'")
    admins = cursor.fetchall()
    if not admins:
        return 0

    cursor.executemany(
        "INSERT INTO notifications (user_id, message, type) VALUES (?, ?, ?)",
        [(admin['id'], message, notification_type) for admin in admins]
    )
    return len(admins)


# ==================== AUTH ROUTES ====================

@app.route('/auth/login', methods=['POST'])
def login():
    """User login"""
    data = request.get_json()
    
    if not data or not data.get('email') or not data.get('password'):
        return jsonify({'success': False, 'message': 'Email and password are required'}), 400
    
    email = data['email']
    password = hashlib.sha256(data['password'].encode()).hexdigest()
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = ? AND password = ?", (email, password))
    user = cursor.fetchone()
    conn.close()
    
    if user:
        session['user_id'] = user['id']
        session['email'] = user['email']
        session['name'] = user['name']
        session['role'] = user['role']
        
        return jsonify({
            'success': True,
            'message': 'Login successful',
            'user': {
                'id': user['id'],
                'name': user['name'],
                'email': user['email'],
                'role': user['role']
            }
        })
    else:
        return jsonify({'success': False, 'message': 'Invalid email or password'}), 401


@app.route('/auth/register', methods=['POST'])
def register():
    """User registration"""
    data = request.get_json()
    
    if not data or not data.get('name') or not data.get('email') or not data.get('password'):
        return jsonify({'success': False, 'message': 'All fields are required'}), 400
    
    name = data['name']
    email = data['email']
    password = hashlib.sha256(data['password'].encode()).hexdigest()
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if email exists
    cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
    if cursor.fetchone():
        conn.close()
        return jsonify({'success': False, 'message': 'Email already registered'}), 400
    
    # Insert new user
    cursor.execute(
        "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
        (name, email, password, 'student')
    )
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()
    
    return jsonify({
        'success': True,
        'message': 'Registration successful! You can now login.',
        'user': {
            'id': user_id,
            'name': name,
            'email': email,
            'role': 'student'
        }
    })


@app.route('/auth/logout', methods=['POST'])
def logout():
    """User logout"""
    session.clear()
    return jsonify({'success': True, 'message': 'Logged out successfully'})


@app.route('/auth/me', methods=['GET'])
def get_current_user():
    """Get current logged in user"""
    if 'user_id' in session:
        return jsonify({
            'success': True,
            'user': {
                'id': session['user_id'],
                'name': session['name'],
                'email': session['email'],
                'role': session['role']
            }
        })
    else:
        return jsonify({'success': False, 'message': 'Not logged in'}), 401


@app.route('/auth/students', methods=['GET'])
@admin_required
def get_all_students():
    """Get all students (Admin only)"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            u.id,
            u.name,
            u.email,
            u.created_at,
            COUNT(e.id) AS total_courses,
            SUM(CASE WHEN e.status = 'active' THEN 1 ELSE 0 END) AS active_courses,
            SUM(CASE WHEN e.status = 'pending' THEN 1 ELSE 0 END) AS pending_courses
        FROM users u
        LEFT JOIN enrollments e ON u.id = e.user_id
        WHERE u.role = 'student'
        GROUP BY u.id, u.name, u.email, u.created_at
        ORDER BY u.name
    """)
    students = cursor.fetchall()
    conn.close()
    
    return jsonify({
        'success': True,
        'students': [dict(row) for row in students]
    })


@app.route('/auth/students/reset', methods=['POST'])
@admin_required
def reset_student_records():
    """Reset a student's enrollment-related records (Admin only)."""
    data = request.get_json(silent=True) or {}
    student_id = data.get('student_id')

    if not student_id:
        return jsonify({'success': False, 'message': 'Student ID is required'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    if str(student_id).strip().lower() == 'all':
        cursor.execute("SELECT id, email FROM users WHERE role = 'student'")
        students = cursor.fetchall()
        student_ids = [row['id'] for row in students]
        student_emails = [row['email'] for row in students]

        removed_enrollments = 0
        removed_notifications = 0

        if student_ids:
            id_placeholders = ','.join(['?'] * len(student_ids))
            cursor.execute(
                f"DELETE FROM enrollments WHERE user_id IN ({id_placeholders})",
                student_ids
            )
            removed_enrollments = cursor.rowcount

        if student_emails:
            email_conditions = ' OR '.join(['message LIKE ?'] * len(student_emails))
            cursor.execute(
                f"DELETE FROM notifications WHERE {email_conditions}",
                [f"%{email}%" for email in student_emails]
            )
            removed_notifications = cursor.rowcount

        cursor.execute("DELETE FROM users WHERE role = 'student'")
        removed_students = cursor.rowcount

        conn.commit()
        conn.close()

        return jsonify({
            'success': True,
            'message': 'All student records have been reset.',
            'removed_students': removed_students,
            'removed_enrollments': removed_enrollments,
            'removed_notifications': removed_notifications
        })

    cursor.execute(
        "SELECT id, name, email FROM users WHERE id = ? AND role = 'student'",
        (student_id,)
    )
    student = cursor.fetchone()

    if not student:
        conn.close()
        return jsonify({'success': False, 'message': 'Student not found'}), 404

    cursor.execute("DELETE FROM enrollments WHERE user_id = ?", (student['id'],))
    removed_enrollments = cursor.rowcount

    # Remove admin notifications generated from this student's actions.
    cursor.execute("DELETE FROM notifications WHERE message LIKE ?", (f"%{student['email']}%",))
    removed_notifications = cursor.rowcount

    conn.commit()
    conn.close()

    return jsonify({
        'success': True,
        'message': f"Records reset for {student['name']}.",
        'removed_enrollments': removed_enrollments,
        'removed_notifications': removed_notifications
    })


@app.route('/auth/students/reset-all', methods=['POST'])
@admin_required
def reset_all_student_records():
    """Reset all student records (Admin only)."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id, email FROM users WHERE role = 'student'")
    students = cursor.fetchall()
    student_ids = [row['id'] for row in students]
    student_emails = [row['email'] for row in students]

    removed_enrollments = 0
    removed_notifications = 0

    if student_ids:
        id_placeholders = ','.join(['?'] * len(student_ids))
        cursor.execute(
            f"DELETE FROM enrollments WHERE user_id IN ({id_placeholders})",
            student_ids
        )
        removed_enrollments = cursor.rowcount

    if student_emails:
        email_conditions = ' OR '.join(['message LIKE ?'] * len(student_emails))
        cursor.execute(
            f"DELETE FROM notifications WHERE {email_conditions}",
            [f"%{email}%" for email in student_emails]
        )
        removed_notifications = cursor.rowcount

    cursor.execute("DELETE FROM users WHERE role = 'student'")
    removed_students = cursor.rowcount

    conn.commit()
    conn.close()

    return jsonify({
        'success': True,
        'message': 'All student records have been reset.',
        'removed_students': removed_students,
        'removed_enrollments': removed_enrollments,
        'removed_notifications': removed_notifications
    })


# ==================== COURSE ROUTES ====================

@app.route('/courses/list', methods=['GET'])
@login_required
def get_all_courses():
    """Get all courses"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT c.* FROM courses c ORDER BY c.code")
    courses = cursor.fetchall()
    conn.close()
    
    return jsonify({
        'success': True,
        'courses': [dict(row) for row in courses]
    })


@app.route('/courses/available', methods=['GET'])
@login_required
def get_available_courses():
    """Get all courses"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM courses ORDER BY code")
    courses = cursor.fetchall()
    conn.close()
    
    return jsonify({
        'success': True,
        'courses': [dict(row) for row in courses]
    })


@app.route('/courses/view', methods=['GET'])
@login_required
def get_course():
    """Get course details by ID"""
    course_id = request.args.get('id')
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID is required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM courses WHERE id = ?", (course_id,))
    course = cursor.fetchone()
    conn.close()
    
    if course:
        return jsonify({
            'success': True,
            'course': dict(course)
        })
    else:
        return jsonify({'success': False, 'message': 'Course not found'}), 404


@app.route('/courses/create', methods=['POST'])
@admin_required
def create_course():
    """Create a new course (Admin only)"""
    data = request.get_json()
    
    required_fields = ['code', 'name', 'credits', 'instructor', 'year', 'term']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'success': False, 'message': f'{field} is required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if course code exists
    cursor.execute("SELECT id FROM courses WHERE code = ?", (data['code'],))
    if cursor.fetchone():
        conn.close()
        return jsonify({'success': False, 'message': 'Course code already exists'}), 400
    
    cursor.execute("""
        INSERT INTO courses (code, name, description, credits, instructor, year, term, semester, schedule, location)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data['code'],
        data['name'],
        data.get('description', ''),
        data['credits'],
        data['instructor'],
        data['year'],
        data['term'],
        data.get('semester', data['term'] + ' Term'),
        data.get('schedule', ''),
        data.get('location', '')
    ))
    
    conn.commit()
    course_id = cursor.lastrowid
    conn.close()
    
    return jsonify({
        'success': True,
        'message': 'Course created successfully',
        'course_id': course_id
    })


@app.route('/courses/update', methods=['POST'])
@admin_required
def update_course():
    """Update a course (Admin only)"""
    data = request.get_json()
    
    if not data.get('id'):
        return jsonify({'success': False, 'message': 'Course ID is required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        UPDATE courses 
        SET code = ?, name = ?, description = ?, credits = ?, 
            instructor = ?, year = ?, term = ?, semester = ?, schedule = ?, location = ?
        WHERE id = ?
    """, (
        data.get('code'),
        data.get('name'),
        data.get('description', ''),
        data.get('credits'),
        data.get('instructor'),
        data.get('year'),
        data.get('term'),
        data.get('semester'),
        data.get('schedule'),
        data.get('location'),
        data['id']
    ))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'message': 'Course updated successfully'
    })


@app.route('/courses/delete', methods=['POST'])
@admin_required
def delete_course():
    """Delete a course (Admin only)"""
    data = request.get_json()
    course_id = data.get('id')
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID is required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Delete enrollments first
    cursor.execute("DELETE FROM enrollments WHERE course_id = ?", (course_id,))
    
    # Delete course
    cursor.execute("DELETE FROM courses WHERE id = ?", (course_id,))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'message': 'Course deleted successfully'
    })


# ==================== ENROLLMENT ROUTES ====================

@app.route('/enrollment/enroll', methods=['POST'])
@login_required
def enroll_course():
    """Submit a course enrollment request"""
    data = request.get_json()
    course_id = data.get('course_id')
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID is required'}), 400
    
    user_id = session['user_id']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if course exists
    cursor.execute("SELECT * FROM courses WHERE id = ?", (course_id,))
    course = cursor.fetchone()
    
    if not course:
        conn.close()
        return jsonify({'success': False, 'message': 'Course not found'}), 404
    
    # Check if already enrolled
    cursor.execute(
        "SELECT id, status FROM enrollments WHERE user_id = ? AND course_id = ?",
        (user_id, course_id)
    )
    existing = cursor.fetchone()
    if existing:
        conn.close()
        return jsonify({'success': False, 'message': 'Already enrolled in this course'}), 400
    
    # Create enrollment request for admin approval
    cursor.execute(
        "INSERT INTO enrollments (user_id, course_id, status) VALUES (?, ?, 'pending')",
        (user_id, course_id)
    )

    # Notify all admins that a new enrollment approval is needed
    cursor.execute("SELECT name, email FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    if user:
        notification_message = (
            f"Student {user['name']} ({user['email']}) requested enrollment: "
            f"{course['code']} - {course['name']}"
        )
        create_admin_notifications(cursor, notification_message, 'enrollment_request')
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'message': 'Enrollment request submitted for approval.'
    })


@app.route('/enrollment/drop', methods=['POST'])
@login_required
def drop_course():
    """Drop a course and notify admin"""
    data = request.get_json()
    course_id = data.get('course_id')
    
    if not course_id:
        return jsonify({'success': False, 'message': 'Course ID is required'}), 400
    
    user_id = session['user_id']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get course info before dropping
    cursor.execute("SELECT * FROM courses WHERE id = ?", (course_id,))
    course = cursor.fetchone()
    
    if not course:
        conn.close()
        return jsonify({'success': False, 'message': 'Course not found'}), 404
    
    # Check if enrolled
    cursor.execute(
        "SELECT id, status FROM enrollments WHERE user_id = ? AND course_id = ?",
        (user_id, course_id)
    )
    enrollment = cursor.fetchone()
    if not enrollment:
        conn.close()
        return jsonify({'success': False, 'message': 'Not enrolled in this course'}), 400
    
    # Get user info for notification
    cursor.execute("SELECT name, email FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    
    # Delete enrollment
    cursor.execute(
        "DELETE FROM enrollments WHERE user_id = ? AND course_id = ?",
        (user_id, course_id)
    )
    
    # Create notification for all admins about dropped course
    if user:
        notification_message = (
            f"Student {user['name']} ({user['email']}) dropped course: "
            f"{course['code']} - {course['name']}"
        )
        create_admin_notifications(cursor, notification_message, 'drop')
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'message': 'Course dropped successfully'
    })


@app.route('/enrollment/my', methods=['GET'])
@login_required
def get_my_enrollments():
    """Get current user's enrollments"""
    user_id = session['user_id']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT e.id, e.enrolled_at, e.status,
               c.id as course_id, c.code, c.name, c.credits, c.instructor, c.schedule, c.location
        FROM enrollments e
        JOIN courses c ON e.course_id = c.id
        WHERE e.user_id = ?
        ORDER BY e.enrolled_at DESC
    """, (user_id,))
    
    enrollments = cursor.fetchall()
    conn.close()
    
    return jsonify({
        'success': True,
        'enrollments': [dict(row) for row in enrollments]
    })


@app.route('/enrollment/credits', methods=['GET'])
@login_required
def get_total_credits():
    """Get total credits for current user"""
    user_id = session['user_id']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT SUM(c.credits) as total_credits
        FROM enrollments e
        JOIN courses c ON e.course_id = c.id
        WHERE e.user_id = ? AND e.status = 'active'
    """, (user_id,))
    
    result = cursor.fetchone()
    conn.close()
    
    return jsonify({
        'success': True,
        'total_credits': result['total_credits'] or 0
    })


# ==================== ADMIN APPROVAL ROUTES ====================

@app.route('/enrollment/pending', methods=['GET'])
@admin_required
def get_pending_enrollments():
    """Get all pending enrollment requests (Admin only)"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT e.id, e.enrolled_at, e.status,
               u.id as student_id, u.name as student_name, u.email as student_email,
               c.id as course_id, c.code as course_code, c.name as course_name, c.credits
        FROM enrollments e
        JOIN users u ON e.user_id = u.id
        JOIN courses c ON e.course_id = c.id
        WHERE e.status = 'pending'
        ORDER BY e.enrolled_at DESC
    """)
    enrollments = cursor.fetchall()
    conn.close()
    
    return jsonify({
        'success': True,
        'enrollments': [dict(row) for row in enrollments]
    })


@app.route('/enrollment/approve', methods=['POST'])
@admin_required
def approve_enrollment():
    """Approve an enrollment request (Admin only)"""
    data = request.get_json()
    enrollment_id = data.get('id')
    
    if not enrollment_id:
        return jsonify({'success': False, 'message': 'Enrollment ID is required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get enrollment details
    cursor.execute("SELECT * FROM enrollments WHERE id = ?", (enrollment_id,))
    enrollment = cursor.fetchone()
    
    if not enrollment:
        conn.close()
        return jsonify({'success': False, 'message': 'Enrollment not found'}), 404
    
    if enrollment['status'] != 'pending':
        conn.close()
        return jsonify({'success': False, 'message': 'Enrollment is not pending'}), 400
    
    # Update enrollment status to active
    cursor.execute("UPDATE enrollments SET status = 'active' WHERE id = ?", (enrollment_id,))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'message': 'Enrollment approved successfully!'
    })


@app.route('/enrollment/reject', methods=['POST'])
@admin_required
def reject_enrollment():
    """Reject an enrollment request (Admin only)"""
    data = request.get_json()
    enrollment_id = data.get('id')
    
    if not enrollment_id:
        return jsonify({'success': False, 'message': 'Enrollment ID is required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get enrollment details
    cursor.execute("SELECT * FROM enrollments WHERE id = ?", (enrollment_id,))
    enrollment = cursor.fetchone()
    
    if not enrollment:
        conn.close()
        return jsonify({'success': False, 'message': 'Enrollment not found'}), 404
    
    if enrollment['status'] != 'pending':
        conn.close()
        return jsonify({'success': False, 'message': 'Enrollment is not pending'}), 400
    
    # Update enrollment status to rejected
    cursor.execute("UPDATE enrollments SET status = 'rejected' WHERE id = ?", (enrollment_id,))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'message': 'Enrollment rejected'
    })


# ==================== STATISTICS ROUTES ====================

@app.route('/stats/overview', methods=['GET'])
@admin_required
def get_stats():
    """Get system overview statistics (Admin only)"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Total users
    cursor.execute("SELECT COUNT(*) as count FROM users WHERE role = 'student'")
    total_students = cursor.fetchone()['count']
    
    # Total courses
    cursor.execute("SELECT COUNT(*) as count FROM courses")
    total_courses = cursor.fetchone()['count']
    
    # Total enrollments
    cursor.execute("SELECT COUNT(*) as count FROM enrollments")
    total_enrollments = cursor.fetchone()['count']
    
    # Pending enrollments
    cursor.execute("SELECT COUNT(*) as count FROM enrollments WHERE status = 'pending'")
    pending_enrollments = cursor.fetchone()['count']
    
    conn.close()
    
    return jsonify({
        'success': True,
        'stats': {
            'total_students': total_students,
            'total_courses': total_courses,
            'total_enrollments': total_enrollments,
            'pending_enrollments': pending_enrollments
        }
})


# ==================== NOTIFICATION ROUTES ====================

@app.route('/notifications', methods=['GET'])
@admin_required
def get_notifications():
    """Get admin notifications"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM notifications 
        WHERE user_id = ? 
        ORDER BY created_at DESC 
        LIMIT 50
    """, (session['user_id'],))
    
    notifications = cursor.fetchall()
    conn.close()
    
    return jsonify({
        'success': True,
        'notifications': [dict(row) for row in notifications]
    })


@app.route('/notifications/unread-count', methods=['GET'])
@admin_required
def get_unread_count():
    """Get count of unread notifications"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT COUNT(*) as count FROM notifications WHERE user_id = ? AND is_read = 0",
        (session['user_id'],)
    )
    count = cursor.fetchone()['count']
    conn.close()
    
    return jsonify({'success': True, 'count': count})


@app.route('/notifications/mark-read', methods=['POST'])
@admin_required
def mark_notifications_read():
    """Mark one or all notifications as read for the current admin."""
    data = request.get_json(silent=True) or {}
    notification_id = data.get('id')

    conn = get_db_connection()
    cursor = conn.cursor()

    if notification_id:
        cursor.execute(
            "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
            (notification_id, session['user_id'])
        )
    else:
        cursor.execute(
            "UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0",
            (session['user_id'],)
        )

    updated = cursor.rowcount
    conn.commit()
    conn.close()

    return jsonify({
        'success': True,
        'updated': updated
    })


# ==================== STATIC FILES ====================

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint for hosting platforms."""
    return jsonify({'success': True, 'status': 'ok'})


@app.route('/')
def serve_index():
    """Serve the main HTML file"""
    return send_from_directory(os.path.join(os.path.dirname(__file__), 'public'), 'index.html')


@app.route('/<path:filename>')
def serve_static(filename):
    """Serve static files"""
    return send_from_directory(os.path.join(os.path.dirname(__file__), 'public'), filename)


# ==================== MAIN ====================

if __name__ == '__main__':
    host = os.getenv('HOST', '0.0.0.0')
    try:
        port = int(os.getenv('PORT', '5000'))
    except ValueError:
        port = 5000
    # Default to non-reloader mode for stable local behavior.
    debug = env_bool('FLASK_DEBUG', False)

    # Initialize database
    init_database()
    print("=" * 50)
    print("Student Course Registration System")
    print(f"Server running on http://localhost:{port}")
    print("=" * 50)
    print("\nDefault Admin Login:")
    print("  Email: admin@example.com")
    print("  Password: admin123")
    print("\nAPI Endpoints:")
    print("  - POST /auth/login")
    print("  - POST /auth/register")
    print("  - POST /auth/logout")
    print("  - GET  /auth/me")
    print("  - GET  /courses/list")
    print("  - POST /enrollment/enroll")
    print("  - POST /enrollment/drop")
    print("  - GET  /enrollment/my")
    print("=" * 50)
    
    app.run(host=host, port=port, debug=debug)
