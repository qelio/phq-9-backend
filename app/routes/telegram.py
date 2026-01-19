from flask import Blueprint, request, jsonify
import uuid
from datetime import datetime
from app import db
from app.models import User, Questionnaire, QuestionnaireResult
from app.services.phq9_calculator import PHQ9Calculator

bp = Blueprint('telegram', __name__, url_prefix='/telegram')


@bp.route('/user/<string:telegram_username>', methods=['GET'])
def get_user_by_telegram(telegram_username):
    """Получение информации о пользователе по Telegram username"""
    try:
        # Добавляем @ если его нет
        if not telegram_username.startswith('@'):
            telegram_username = f'@{telegram_username}'

        user = User.query.filter_by(telegram_username=telegram_username).first()

        if not user:
            return jsonify({'error': 'Пользователь не найден'}), 404

        return jsonify({
            'id': str(user.id),
            'email': user.email,
            'full_name': user.full_name,
            'telegram_username': user.telegram_username,
            'telegram_chat_id': user.telegram_chat_id,
            'is_active': user.is_active
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/submit-test', methods=['POST'])
def submit_telegram_test():
    """Отправка результатов теста из Telegram"""
    try:
        data = request.get_json()

        # Валидация
        telegram_username = data.get('telegram_username')
        if not telegram_username:
            return jsonify({'error': 'Требуется telegram_username'}), 400

        # Форматируем username
        if not telegram_username.startswith('@'):
            telegram_username = f'@{telegram_username}'

        user = User.query.filter_by(telegram_username=telegram_username).first()
        if not user:
            return jsonify({'error': 'Пользователь не найден'}), 404

        # Проверяем активность пользователя
        if not user.is_active:
            return jsonify({'error': 'Аккаунт деактивирован'}), 403

        # Получаем данные теста
        test_data = data.get('test_data')
        if not test_data:
            return jsonify({'error': 'Требуются данные теста'}), 400

        questionnaire_code = test_data.get('questionnaire_code')
        if not questionnaire_code:
            return jsonify({'error': 'Требуется questionnaire_code'}), 400

        # Для PHQ-9
        if questionnaire_code == 'phq9':
            answers = test_data.get('answers', [])

            # Проверяем количество ответов
            if len(answers) != 9:
                return jsonify({'error': 'Для PHQ-9 требуется 9 ответов'}), 400

            # Проверяем значения ответов
            for answer in answers:
                if answer not in [0, 1, 2, 3]:
                    return jsonify({'error': 'Ответы должны быть 0, 1, 2 или 3'}), 400

            # Преобразуем ответы для калькулятора
            answers_for_calc = [{'value': answer} for answer in answers]

            # Рассчитываем результат
            result = PHQ9Calculator.calculate(answers_for_calc)

            # Находим опросник
            questionnaire = Questionnaire.query.filter_by(code='phq9').first()
            if not questionnaire:
                return jsonify({'error': 'Опросник не найден'}), 404

            # Сохраняем результат
            questionnaire_result = QuestionnaireResult(
                id=uuid.uuid4(),
                user_id=user.id,
                questionnaire_id=questionnaire.id,
                total_score=result.total_score,
                answers={str(i + 1): answer for i, answer in enumerate(answers)},
                severity=result.severity.value,
                interpretation=result.interpretation,
                result_metadata={
                    'client_type': 'telegram',
                    'test_timestamp': datetime.utcnow().isoformat(),
                    'chat_id': data.get('chat_id')
                }
            )

            # Обновляем chat_id если нужно
            chat_id = data.get('chat_id')
            if chat_id and (not user.telegram_chat_id or user.telegram_chat_id != chat_id):
                user.telegram_chat_id = chat_id

            db.session.add(questionnaire_result)
            db.session.commit()

            # Проверяем, нужна ли интерпретация администратором
            requires_attention = result.has_suicidal_risk or result.total_score >= 10

            # Если нужна интерпретация, можно отправить уведомление администраторам
            if requires_attention:
                # Здесь можно добавить логику уведомления администраторов
                pass

            return jsonify({
                'message': 'Тест успешно сохранен',
                'result_id': str(questionnaire_result.id),
                'total_score': result.total_score,
                'severity': result.severity.value,
                'has_suicidal_risk': result.has_suicidal_risk,
                'requires_attention': requires_attention,
                'created_at': questionnaire_result.created_at.isoformat()
            }), 201

        return jsonify({'error': 'Неподдерживаемый опросник'}), 400

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@bp.route('/history/<string:telegram_username>', methods=['GET'])
def get_telegram_history(telegram_username):
    """Получение истории тестов для Telegram пользователя"""
    try:
        # Форматируем username
        if not telegram_username.startswith('@'):
            telegram_username = f'@{telegram_username}'

        user = User.query.filter_by(telegram_username=telegram_username).first()
        if not user:
            return jsonify({'error': 'Пользователь не найден'}), 404

        # Получаем результаты
        results = QuestionnaireResult.query.filter_by(
            user_id=user.id
        ).join(
            Questionnaire
        ).order_by(
            QuestionnaireResult.created_at.desc()
        ).all()

        results_list = []
        for result in results:
            results_list.append({
                'id': str(result.id),
                'questionnaire_name': result.questionnaire.name,
                'questionnaire_code': result.questionnaire.code,
                'total_score': result.total_score,
                'severity': result.severity,
                'is_interpreted': result.is_interpreted,
                'interpretation_comment': result.interpretation_comment,
                'created_at': result.created_at.isoformat(),
                'date_formatted': result.created_at.strftime('%d.%m.%Y %H:%M')
            })

        return jsonify({
            'user': {
                'id': str(user.id),
                'full_name': user.full_name,
                'email': user.email,
                'telegram_username': user.telegram_username
            },
            'results': results_list,
            'total_count': len(results_list)
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/send-message', methods=['POST'])
def send_telegram_message():
    """Отправка сообщения пользователю через Telegram бота"""
    try:
        data = request.get_json()

        chat_id = data.get('chat_id')
        text = data.get('text')

        if not chat_id or not text:
            return jsonify({'error': 'Требуется chat_id и text'}), 400

        # Импортируем здесь, чтобы избежать циклических импортов
        import requests
        import os

        bot_token = os.environ.get('TELEGRAM_BOT_TOKEN')
        if not bot_token:
            return jsonify({'error': 'TELEGRAM_BOT_TOKEN не настроен'}), 500

        # Отправляем сообщение через Telegram API
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {
            'chat_id': chat_id,
            'text': text,
            'parse_mode': 'HTML'
        }

        response = requests.post(url, json=payload, timeout=10)

        if response.status_code == 200:
            return jsonify({'ok': True}), 200
        else:
            return jsonify({
                'error': 'Ошибка отправки сообщения в Telegram',
                'details': response.json()
            }), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/users/with-chat-id', methods=['GET'])
def get_users_with_chat_id():
    """Получение списка пользователей с Telegram chat_id (для администраторов)"""
    try:
        # Проверка прав администратора (можно добавить декоратор admin_required)
        users = User.query.filter(
            User.telegram_chat_id.isnot(None),
            User.is_active == True
        ).all()

        users_list = []
        for user in users:
            users_list.append({
                'id': str(user.id),
                'email': user.email,
                'full_name': user.full_name,
                'telegram_username': user.telegram_username,
                'telegram_chat_id': user.telegram_chat_id,
                'results_count': len(user.results)
            })

        return jsonify({'users': users_list}), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400