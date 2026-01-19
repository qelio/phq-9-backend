# app/routes/profile.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
import uuid
from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from app import db
from app.models import QuestionnaireResult, User, Interpretation, Questionnaire
from app.schemas import InterpretationCreate

bp = Blueprint('profile', __name__)


# app/routes/profile.py (дополнить к существующему)
@bp.route('/update', methods=['PUT'])
@jwt_required()
def update_profile():
    """Обновление профиля пользователя"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()

        user = User.query.get(uuid.UUID(user_id))
        if not user:
            return jsonify({'error': 'Пользователь не найден'}), 404

        # Обновляем разрешенные поля
        allowed_fields = ['full_name', 'phone', 'date_of_birth', 'gender']

        for field in allowed_fields:
            if field in data:
                if field == 'date_of_birth' and data[field]:
                    user.date_of_birth = datetime.strptime(data[field], '%Y-%m-%d').date()
                else:
                    setattr(user, field, data[field])

        user.updated_at = datetime.utcnow()
        db.session.commit()

        return jsonify({
            'message': 'Профиль успешно обновлен',
            'user': {
                'id': str(user.id),
                'email': user.email,
                'full_name': user.full_name,
                'phone': user.phone,
                'date_of_birth': str(user.date_of_birth) if user.date_of_birth else None,
                'gender': user.gender,
                'telegram_username': user.telegram_username,
                'is_admin': user.is_admin,
                'created_at': user.created_at.isoformat() if user.created_at else None
            }
        }), 200

    except ValueError as e:
        return jsonify({'error': 'Неверный формат даты'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@bp.route('/change-password', methods=['POST'])
@jwt_required()
def change_password():
    """Смена пароля"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()

        user = User.query.get(uuid.UUID(user_id))
        if not user:
            return jsonify({'error': 'Пользователь не найден'}), 404

        if not check_password_hash(user.password_hash, data.get('old_password')):
            return jsonify({'error': 'Текущий пароль неверен'}), 400

        if len(data.get('new_password', '')) < 6:
            return jsonify({'error': 'Новый пароль должен быть не менее 6 символов'}), 400

        user.password_hash = generate_password_hash(data['new_password'])
        user.updated_at = datetime.utcnow()
        db.session.commit()

        return jsonify({'message': 'Пароль успешно изменен'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@bp.route('/telegram/unlink', methods=['POST'])
@jwt_required()
def unlink_telegram():
    """Отвязка Telegram аккаунта"""
    try:
        user_id = get_jwt_identity()

        user = User.query.get(uuid.UUID(user_id))
        if not user:
            return jsonify({'error': 'Пользователь не найден'}), 404

        user.telegram_username = None
        user.telegram_chat_id = None
        user.updated_at = datetime.utcnow()
        db.session.commit()

        return jsonify({'message': 'Telegram успешно отвязан'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400