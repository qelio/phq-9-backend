# app/utils/validators.py
from functools import wraps
from flask import request, jsonify
import re
import uuid


def validate_email(email):
    """Валидация email"""
    if not email or not isinstance(email, str):
        return False, "Email is required"

    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, email):
        return False, "Invalid email format"

    return True, email


def validate_password(password):
    """Валидация пароля"""
    if not password or not isinstance(password, str):
        return False, "Password is required"

    if len(password) < 6:
        return False, "Password must be at least 6 characters"

    return True, password


def validate_uuid(uuid_str):
    """Валидация UUID"""
    try:
        uuid_obj = uuid.UUID(uuid_str)
        return True, str(uuid_obj)
    except ValueError:
        return False, "Invalid UUID format"


# Декоратор для валидации запросов
def validate_request(schema_name):
    """
    Декоратор для валидации входящих запросов
    Пример использования: @validate_request('user_create')
    """

    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            data = request.get_json() or {}
            is_valid, errors = validate_data(schema_name, data)

            if not is_valid:
                return jsonify({
                    'error': 'Validation failed',
                    'details': errors
                }), 400

            # Добавляем валидированные данные в request
            request.validated_data = data
            return f(*args, **kwargs)

        return wrapper

    return decorator


def validate_data(schema_name, data):
    """Валидация данных по схеме"""

    if schema_name == 'user_create':
        errors = {}

        # Email
        is_valid, msg = validate_email(data.get('email'))
        if not is_valid:
            errors['email'] = msg

        # Password
        is_valid, msg = validate_password(data.get('password'))
        if not is_valid:
            errors['password'] = msg

        # Optional fields
        for field in ['full_name', 'phone', 'telegram_username']:
            value = data.get(field)
            if value is not None and not isinstance(value, str):
                errors[field] = f"{field} must be a string"

        return len(errors) == 0, errors

    elif schema_name == 'user_login':
        errors = {}

        is_valid, msg = validate_email(data.get('email'))
        if not is_valid:
            errors['email'] = msg

        if not data.get('password'):
            errors['password'] = "Password is required"

        return len(errors) == 0, errors

    elif schema_name == 'questionnaire_submit':
        errors = {}

        # Questionnaire code
        code = data.get('questionnaire_code')
        if not code or not isinstance(code, str):
            errors['questionnaire_code'] = "Questionnaire code is required"
        elif code not in ['phq9']:
            errors['questionnaire_code'] = f"Unsupported questionnaire: {code}"

        # Client type
        client_type = data.get('client_type', 'web')
        if client_type not in ['web', 'mobile', 'telegram']:
            errors['client_type'] = "Invalid client type"

        # Answers
        answers = data.get('answers')
        if not answers or not isinstance(answers, list):
            errors['answers'] = "Answers must be a list"
        else:
            for i, answer in enumerate(answers):
                if not isinstance(answer, dict):
                    errors[f'answers[{i}]'] = "Answer must be an object"
                    continue

                # Question ID
                qid = answer.get('question_id')
                if not qid or not isinstance(qid, str):
                    errors[f'answers[{i}].question_id'] = "Question ID is required"

                # Value
                value = answer.get('value')
                if value is None:
                    errors[f'answers[{i}].value'] = "Value is required"
                elif not isinstance(value, int):
                    errors[f'answers[{i}].value'] = "Value must be an integer"
                elif value < 0 or value > 3:
                    errors[f'answers[{i}].value'] = "Value must be between 0 and 3"

        return len(errors) == 0, errors

    else:
        # Для неизвестных схем просто пропускаем валидацию
        return True, {}