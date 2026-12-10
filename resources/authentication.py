from flask import request, current_app, Response
from flask_restful import Resource
from flask_bcrypt import Bcrypt
from flask_jwt_extended import create_access_token, create_refresh_token, jwt_required, get_jwt_identity
from models import db, Users
from datetime import datetime
import hashlib
import hmac
from html import escape
import re
from urllib.parse import urlencode
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from resources.decorators import admin_required
from resources.email_utils import (
    send_account_update_email,
    send_password_reset_email,
    send_welcome_email,
)

bcrypt = Bcrypt()
USER_ROLES = {"admin", "finance_officer", "store_manager", "engineer", "sales_officer"}


def _reset_secret():
    return current_app.config.get("PASSWORD_RESET_SECRET_KEY") or current_app.config["JWT_SECRET_KEY"]


def _reset_serializer():
    return URLSafeTimedSerializer(_reset_secret(), salt="lamps91-password-reset")


def _password_fingerprint(password_hash):
    return hmac.new(
        str(_reset_secret()).encode("utf-8"),
        password_hash.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _notify_account_created(user):
    result = send_welcome_email(user.email, user.name)
    if result.get("error"):
        current_app.logger.error("Welcome email could not be sent for user %s", user.id)
    return not result.get("error")

# ==================== VALIDATION FUNCTIONS ====================

def validate_email(email):
    """Validate email format using regex"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def validate_password_strength(password):
    """
    Validate password strength:
    - At least 8 characters
    - At least 1 uppercase letter
    - At least 1 lowercase letter
    - At least 1 number
    - At least 1 special character  
    """
    if len(password) < 8:
        return False, "Password must be at least 8 characters long!"
    
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least 1 uppercase letter!"
    
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least 1 lowercase letter!"
    
    if not re.search(r'[0-9]', password):
        return False, "Password must contain at least 1 number!"
    
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False, "Password must contain at least 1 special character (e.g., !@#$%^&*)!"
    
    return True, "Password is strong!"


def validate_phone(phone):
    """Validate Kenyan phone number format"""
    # Remove any spaces or special characters
    cleaned = re.sub(r'[\s\-\(\)]', '', phone)
    # Check if it matches Kenyan format: 0712345678 or +254712345678
    pattern = r'^(\+254|0)[17]\d{8}$'
    return re.match(pattern, cleaned) is not None


class Register(Resource):
    def post(self):
        data = request.get_json(silent=True) or {}
        
        # Validate required fields
        required = ["name", "email", "phone", "password"]
        if not all(field in data for field in required):
            return {"error": "Missing required fields!"}, 400
        if not all(isinstance(data[field], str) and data[field].strip() for field in required):
            return {"error": "All required fields must be non-empty strings!"}, 400
        data["name"] = data["name"].strip()
        data["email"] = data["email"].strip().lower()
        data["phone"] = data["phone"].strip()

        # Validate email format
        if not validate_email(data["email"]):
            return {"error": "Invalid email format! Example: user@domain.com"}, 400
        
        # Validate phone format (Kenyan)
        if not validate_phone(data["phone"]):
            return {"error": "Invalid phone number! Use format: 0712345678 or +254712345678"}, 400
        
        # Validate password strength
        is_valid, message = validate_password_strength(data["password"])
        if not is_valid:
            return {"error": message}, 400
        
        # Check if user exists
        if Users.query.filter_by(email=data["email"]).first():
            return {"error": "Email already registered!"}, 400
        
        if Users.query.filter_by(phone=data["phone"]).first():
            return {"error": "Phone already registered!"}, 400
        
        # Hash password
        hashed_password = bcrypt.generate_password_hash(data["password"]).decode('utf-8')
        
        # Create user
        user = Users(
            name=data["name"],
            email=data["email"],
            phone=data["phone"],
            password=hashed_password,
            # Public registration must never let callers assign privileged roles.
            role="sales_officer"
        )
        
        db.session.add(user)
        db.session.commit()
        
        email_sent = _notify_account_created(user)
        return {
            "message": "User created successfully!",
            "user": user.to_dict(),
            "welcome_email_sent": email_sent,
        }, 201


class UserList(Resource):
    @jwt_required()
    @admin_required
    def get(self):
        users = Users.query.filter_by(deleted_at=None).order_by(Users.id).all()
        return [user.to_dict() for user in users], 200

    @jwt_required()
    @admin_required
    def post(self):
        data = request.get_json(silent=True) or {}
        required = {"name", "email", "phone", "password", "role"}
        if not required.issubset(data):
            return {"error": "Name, email, phone, password, and role are required!"}, 400
        if not all(isinstance(data[field], str) and data[field].strip() for field in required):
            return {"error": "All user fields must be non-empty strings!"}, 400
        data["email"] = data["email"].strip().lower()
        data["phone"] = data["phone"].strip()
        data["name"] = data["name"].strip()
        data["role"] = data["role"].strip()
        if not validate_email(data["email"]):
            return {"error": "Invalid email format!"}, 400
        if not validate_phone(data["phone"]):
            return {"error": "Invalid Kenyan phone number!"}, 400
        valid_password, message = validate_password_strength(data["password"])
        if not valid_password:
            return {"error": message}, 400
        if data["role"] not in USER_ROLES:
            return {"error": "Invalid user role!"}, 400
        if Users.query.filter_by(email=data["email"]).first():
            return {"error": "Email already registered!"}, 400
        if Users.query.filter_by(phone=data["phone"]).first():
            return {"error": "Phone already registered!"}, 400

        user = Users(
            name=data["name"].strip(),
            email=data["email"].strip().lower(),
            phone=data["phone"].strip(),
            password=bcrypt.generate_password_hash(data["password"]).decode("utf-8"),
            role=data["role"],
        )
        db.session.add(user)
        db.session.commit()
        email_sent = _notify_account_created(user)
        return {
            "message": "User created successfully!",
            "user": user.to_dict(),
            "welcome_email_sent": email_sent,
        }, 201


class UserResource(Resource):
    @jwt_required()
    @admin_required
    def get(self, user_id):
        user = Users.query.filter_by(id=user_id, deleted_at=None).first()
        if not user:
            return {"error": "User not found!"}, 404
        return user.to_dict(), 200

    @jwt_required()
    @admin_required
    def patch(self, user_id):
        user = Users.query.filter_by(id=user_id, deleted_at=None).first()
        if not user:
            return {"error": "User not found!"}, 404
        data = request.get_json(silent=True) or {}
        allowed_fields = {"name", "email", "phone", "role", "is_active"}
        if not data or set(data) - allowed_fields:
            return {"error": "Provide only name, email, phone, role, or is_active!"}, 400

        changed_fields = []
        old_email = user.email
        old_name = user.name
        for field in ("name", "email", "phone", "role"):
            if field not in data:
                continue
            if not isinstance(data[field], str) or not data[field].strip():
                return {"error": f"{field} must be a non-empty string!"}, 400
            value = data[field].strip()
            if field == "email":
                value = value.lower()
                if not validate_email(value):
                    return {"error": "Invalid email format!"}, 400
                existing = Users.query.filter(Users.email == value, Users.id != user.id).first()
                if existing:
                    return {"error": "Email already registered!"}, 400
            elif field == "phone":
                if not validate_phone(value):
                    return {"error": "Invalid Kenyan phone number!"}, 400
                existing = Users.query.filter(Users.phone == value, Users.id != user.id).first()
                if existing:
                    return {"error": "Phone already registered!"}, 400
            elif field == "role" and value not in USER_ROLES:
                return {"error": "Invalid user role!"}, 400
            if getattr(user, field) != value:
                setattr(user, field, value)
                changed_fields.append(field)

        if "is_active" in data:
            if not isinstance(data["is_active"], bool):
                return {"error": "is_active must be true or false!"}, 400
            if user.is_active != data["is_active"]:
                user.is_active = data["is_active"]
                changed_fields.append("account status")

        db.session.commit()
        if changed_fields:
            recipients = {old_email, user.email}
            for recipient in recipients:
                result = send_account_update_email(recipient, user.name or old_name, changed_fields)
                if result.get("error"):
                    current_app.logger.error("Account update email could not be sent for user %s", user.id)
        return {"user": user.to_dict(), "updated_fields": changed_fields}, 200

    @jwt_required()
    @admin_required
    def delete(self, user_id):
        user = Users.query.filter_by(id=user_id, deleted_at=None).first()
        if not user:
            return {"error": "User not found!"}, 404
        if str(get_jwt_identity()) == str(user.id):
            return {"error": "You cannot delete your own account!"}, 400
        user.deleted_at = datetime.utcnow()
        user.is_active = False
        db.session.commit()
        return {"message": "User deleted successfully!"}, 200


class ForgotPassword(Resource):
    def post(self):
        data = request.get_json(silent=True) or {}
        email = data.get("email", "")
        if not isinstance(email, str) or not validate_email(email):
            return {"error": "A valid email is required!"}, 400

        # Keep the response identical for existing and unknown addresses.
        response = {"message": "If an active account matches that email, reset instructions have been sent."}
        user = Users.query.filter_by(email=email.strip().lower(), deleted_at=None, is_active=True).first()
        if not user:
            return response, 200

        token = _reset_serializer().dumps({
            "user_id": user.id,
            "password_fingerprint": _password_fingerprint(user.password),
        })

        reset_url = current_app.config.get("PASSWORD_RESET_URL") or "http://127.0.0.1:5000/reset-password"
        separator = "&" if "?" in reset_url else "?"
        reset_link = f"{reset_url}{separator}{urlencode({'token': token})}"
        result = send_password_reset_email(user.email, reset_link)
        if result.get("error"):
            current_app.logger.error("Password reset email could not be sent for user %s", user.id)
        return response, 200


class ResetPassword(Resource):
    def get(self):
        token = request.args.get("token", "")
        if not token:
            return Response(
                "<h2>Password reset link is missing its token.</h2>",
                status=400,
                mimetype="text/html",
            )
        token = escape(token, quote=True)
        html = f"""<!doctype html>
<html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Reset password</title></head>
<body style="font-family:Arial,sans-serif;max-width:420px;margin:48px auto;padding:0 16px">
<h2>Reset your LAMPS91 password</h2>
<form method="post" action="/reset-password">
<input type="hidden" name="token" value="{token}">
<label>New password<br><input name="password" type="password" required minlength="8" autocomplete="new-password"></label><br><br>
<label>Confirm new password<br><input name="confirm_password" type="password" required minlength="8" autocomplete="new-password"></label><br><br>
<button type="submit">Reset password</button>
</form></body></html>"""
        return Response(html, status=200, mimetype="text/html")

    def post(self):
        data = request.get_json(silent=True) or request.form.to_dict()
        token = data.get("token")
        password = data.get("password")
        confirm_password = data.get("confirm_password")
        if not token or not password or not confirm_password:
            return {"error": "Token, new password, and password confirmation are required!"}, 400
        if password != confirm_password:
            return {"error": "Passwords do not match!"}, 400
        valid_password, message = validate_password_strength(password)
        if not valid_password:
            return {"error": message}, 400

        try:
            token_data = _reset_serializer().loads(token, max_age=15 * 60)
        except (BadSignature, SignatureExpired):
            return {"error": "Reset link is invalid or has expired!"}, 400

        user = Users.query.filter_by(
            id=token_data.get("user_id"),
            deleted_at=None,
            is_active=True,
        ).first()
        if not user or not hmac.compare_digest(
            token_data.get("password_fingerprint", ""),
            _password_fingerprint(user.password),
        ):
            return {"error": "Reset link is invalid or has expired!"}, 400

        user.password = bcrypt.generate_password_hash(password).decode("utf-8")
        db.session.commit()
        if request.form:
            return Response(
                "<h2>Password reset successfully. You can now sign in with your new password.</h2>",
                status=200,
                mimetype="text/html",
            )
        return {"message": "Password reset successfully. You can now sign in with your new password."}, 200


class Login(Resource):
    def post(self):
        data = request.get_json()
        
        if not data.get("email") or not data.get("password"):
            return {"error": "Email and password required!"}, 400

         # Validate email format
        if not validate_email(data["email"]):
            return {"error": "Invalid email format!"}, 400
        
        user = Users.query.filter_by(email=data["email"], deleted_at=None).first()
        
        if not user:
            return {"error": "Invalid credentials!"}, 401
        
        if not bcrypt.check_password_hash(user.password, data["password"]):
            return {"error": "Invalid credentials!"}, 401
        
        if not user.is_active:
            return {"error": "Account deactivated!"}, 401
        
        access_token = create_access_token(identity=str(user.id))
        refresh_token = create_refresh_token(identity=str(user.id))
        
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": user.to_dict()
        }, 200


class RefreshToken(Resource):
    @jwt_required(refresh=True)
    def post(self):
        user_id = get_jwt_identity()
        new_access_token = create_access_token(identity=user_id)
        return {"access_token": new_access_token}, 200


class Logout(Resource):
    @jwt_required()
    def post(self):
        # With JWT, logout is handled on client side (remove token)
        return {"message": "Logged out successfully!"}, 200
