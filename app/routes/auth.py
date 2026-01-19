# app/routes/auth.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token, create_refresh_token,
    jwt_required, get_jwt_identity, get_jwt
)
from werkzeug.security import generate_password_hash, check_password_hash
import uuid
from datetime import datetime, timedelta
from app import db
from app.models import User, UserSession

bp = Blueprint('auth', __name__)


@bp.route('/register', methods=['POST'])
def register():
    """Регистрация нового пользователя"""
    try:
        data = request.get_json()

        # Простая валидация
        if not data.get('email') or not data.get('password'):
            return jsonify({'error': 'Email и пароль обязательны'}), 400

        # Проверяем, существует ли пользователь
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'error': 'Email уже зарегистрирован'}), 400

        # Создаем пользователя
        user = User(
            id=uuid.uuid4(),
            email=data['email'],
            password_hash=generate_password_hash(data['password']),
            full_name=data.get('full_name'),
            phone=data.get('phone'),
            telegram_username=data.get('telegram_username')
        )

        db.session.add(user)
        db.session.commit()

        return jsonify({
            'message': 'Пользователь успешно зарегистрирован',
            'user_id': str(user.id)
        }), 201

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/login', methods=['POST'])
def login():
    """Вход в систему"""
    try:
        data = request.get_json()

        # Простая валидация
        if not data.get('email') or not data.get('password'):
            return jsonify({'error': 'Email и пароль обязательны'}), 400

        # Находим пользователя
        user = User.query.filter_by(email=data['email']).first()
        if not user or not check_password_hash(user.password_hash, data['password']):
            return jsonify({'error': 'Неверный email или пароль'}), 401

        if not user.is_active:
            return jsonify({'error': 'Аккаунт деактивирован'}), 403

        # Создаем JWT токены
        access_token = create_access_token(
            identity=str(user.id),
            additional_claims={
                'email': user.email,
                'is_admin': user.is_admin
            }
        )
        refresh_token = create_refresh_token(identity=str(user.id))

        # Получаем JTI из созданного токена
        # Для этого нужно декодировать токен или использовать альтернативный подход
        # Вместо get_jwt() создадим свой jti
        jti = str(uuid.uuid4())

        # Сохраняем сессию
        session = UserSession(
            id=uuid.uuid4(),
            user_id=user.id,
            jti=jti,
            token_type='access',
            expires_at=datetime.utcnow() + timedelta(hours=1)  # Срок действия токена
        )
        db.session.add(session)
        db.session.commit()

        return jsonify({
            'access_token': access_token,
            'refresh_token': refresh_token,
            'user': {
                'id': str(user.id),
                'email': user.email,
                'full_name': user.full_name,
                'phone': user.phone,
                'telegram_username': user.telegram_username,
                'date_of_birth': str(user.date_of_birth) if user.date_of_birth else None,
                'gender': user.gender,
                'is_admin': user.is_admin,
                'created_at': user.created_at.isoformat() if user.created_at else None
            }
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    """Обновление access токена"""
    try:
        user_id = get_jwt_identity()

        # Проверяем существование пользователя
        user = User.query.get(uuid.UUID(user_id))
        if not user or not user.is_active:
            return jsonify({'error': 'Пользователь не найден или не активен'}), 401

        # Создаем новый access токен
        new_access_token = create_access_token(
            identity=user_id,
            additional_claims={
                'email': user.email,
                'is_admin': user.is_admin
            }
        )

        # Создаем новую сессию
        jti = str(uuid.uuid4())
        session = UserSession(
            id=uuid.uuid4(),
            user_id=user.id,
            jti=jti,
            token_type='access',
            expires_at=datetime.utcnow() + timedelta(hours=1)
        )
        db.session.add(session)
        db.session.commit()

        return jsonify({
            'access_token': new_access_token
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """Выход из системы"""
    try:
        # Получаем jti из токена
        jti = get_jwt()['jti']

        # Находим и отзываем сессию
        session = UserSession.query.filter_by(jti=jti).first()
        if session:
            session.revoked = True
            db.session.commit()

        return jsonify({'message': 'Успешный выход'}), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/telegram/link', methods=['POST'])
@jwt_required()
def link_telegram():
    """Привязка Telegram аккаунта"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()

        if not data.get('telegram_username') or not data.get('verification_code'):
            return jsonify({'error': 'Требуется telegram_username и verification_code'}), 400

        user = User.query.get(uuid.UUID(user_id))
        if not user:
            return jsonify({'error': 'Пользователь не найден'}), 404

        # Проверяем, не привязан ли уже этот Telegram
        existing_user = User.query.filter_by(
            telegram_username=data['telegram_username']
        ).first()

        if existing_user and existing_user.id != user.id:
            return jsonify({'error': 'Этот Telegram уже привязан к другому аккаунту'}), 400

        user.telegram_username = data['telegram_username']
        db.session.commit()

        return jsonify({
            'message': 'Telegram успешно привязан',
            'telegram_username': user.telegram_username
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """Получение профиля пользователя"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(uuid.UUID(user_id))

        if not user:
            return jsonify({'error': 'Пользователь не найден'}), 404

        return jsonify({
            'id': str(user.id),
            'email': user.email,
            'full_name': user.full_name,
            'phone': user.phone,
            'telegram_username': user.telegram_username,
            'date_of_birth': str(user.date_of_birth) if user.date_of_birth else None,
            'gender': user.gender,
            'is_admin': user.is_admin,
            'created_at': user.created_at.isoformat() if user.created_at else None
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400