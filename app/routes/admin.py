# app/routes/admin.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
import uuid
from datetime import datetime
from app import db
from app.models import QuestionnaireResult, User, Interpretation, Questionnaire
from app.schemas import InterpretationCreate

bp = Blueprint('admin', __name__)


def admin_required(fn):
    """Декоратор для проверки прав администратора"""

    @jwt_required()
    def wrapper(*args, **kwargs):
        user_id = get_jwt_identity()
        user = User.query.get(uuid.UUID(user_id))

        if not user or not user.is_admin:
            return jsonify({'error': 'Требуются права администратора'}), 403

        return fn(*args, **kwargs)

    wrapper.__name__ = fn.__name__
    return wrapper


@bp.route('/results/pending', methods=['GET'])
@admin_required
def get_pending_results():
    """Получение результатов, требующих интерпретации"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)

        # Фильтруем результаты с высоким баллом или суицидальным риском
        query = QuestionnaireResult.query.filter(
            QuestionnaireResult.is_interpreted == False
        ).order_by(QuestionnaireResult.created_at.desc())

        results = query.paginate(page=page, per_page=per_page, error_out=False)

        results_list = []
        for result in results.items:
            # Проверяем суицидальный риск (ответ на 9-й вопрос > 0)
            has_suicidal_risk = result.answers.get('9', 0) > 0

            results_list.append({
                'id': str(result.id),
                'user': {
                    'id': str(result.user_rel.id),
                    'full_name': result.user_rel.full_name,
                    'email': result.user_rel.email
                },
                'questionnaire_name': result.questionnaire.name,
                'total_score': result.total_score,
                'severity': result.severity,
                'has_suicidal_risk': has_suicidal_risk,
                'created_at': result.created_at.isoformat()
            })
            print(result)
        return jsonify({
            'results': results_list,
            'total': results.total,
            'page': results.page,
            'per_page': results.per_page,
            'pages': results.pages
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/results/<string:result_id>/interpret', methods=['POST'])
@admin_required
def interpret_result(result_id):
    """Добавление интерпретации администратором"""
    try:
        admin_id = get_jwt_identity()
        data = request.get_json()
        schema = InterpretationCreate(**data)
        result = QuestionnaireResult.query.get(uuid.UUID(result_id))
        if not result:
            return jsonify({'error': 'Результат не найден'}), 404

        # Создаем интерпретацию
        interpretation = Interpretation(
            id=uuid.uuid4(),
            result_id=result.id,
            admin_id=uuid.UUID(admin_id),
            comment=schema.comment,
            recommendations=schema.recommendations,
            status=schema.status
        )

        # Обновляем результат
        result.is_interpreted = True
        result.interpreted_by = uuid.UUID(admin_id)
        result.interpretation_comment = schema.comment
        result.interpretation_date = datetime.utcnow()

        db.session.add(interpretation)
        db.session.commit()

        # Здесь можно добавить уведомление пользователя
        # Например, отправку email или сообщение в Telegram

        return jsonify({
            'message': 'Интерпретация успешно добавлена',
            'interpretation_id': str(interpretation.id),
            'result_id': str(result.id)
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@bp.route('/users', methods=['GET'])
@admin_required
def get_users():
    """Получение списка пользователей (для администратора)"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        search = request.args.get('search', '')

        query = User.query

        if search:
            query = query.filter(
                db.or_(
                    User.email.ilike(f'%{search}%'),
                    User.full_name.ilike(f'%{search}%'),
                    User.telegram_username.ilike(f'%{search}%')
                )
            )

        users = query.order_by(User.created_at.desc()) \
            .paginate(page=page, per_page=per_page, error_out=False)

        users_list = []
        for user in users.items:
            users_list.append({
                'id': str(user.id),
                'email': user.email,
                'full_name': user.full_name,
                'telegram_username': user.telegram_username,
                'is_active': user.is_active,
                'is_admin': user.is_admin,
                'results_count': len(user.results),
                'created_at': user.created_at.isoformat()
            })

        return jsonify({
            'users': users_list,
            'total': users.total,
            'page': users.page,
            'per_page': users.per_page,
            'pages': users.pages
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/statistics', methods=['GET'])
@admin_required
def get_statistics():
    """Получение статистики (для администратора)"""
    try:
        # Общая статистика
        total_users = User.query.count()
        total_results = QuestionnaireResult.query.count()
        total_pending = QuestionnaireResult.query.filter_by(is_interpreted=False).count()

        # Статистика по PHQ-9
        phq9_results = QuestionnaireResult.query.join(
            Questionnaire
        ).filter(
            Questionnaire.code == 'phq9'
        ).all()

        severity_distribution = {
            'Minimal or none': 0,
            'Mild': 0,
            'Moderate': 0,
            'Moderately severe': 0,
            'Severe': 0
        }

        for result in phq9_results:
            if result.severity in severity_distribution:
                severity_distribution[result.severity] += 1

        return jsonify({
            'total_users': total_users,
            'total_results': total_results,
            'total_pending_interpretations': total_pending,
            'phq9_statistics': {
                'total_tests': len(phq9_results),
                'severity_distribution': severity_distribution,
                'average_score': sum(r.total_score for r in phq9_results) / len(phq9_results) if phq9_results else 0
            }
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400

# app/routes/admin.py (дополнить)
@bp.route('/users/<string:user_id>/status', methods=['PUT'])
@admin_required
def toggle_user_status(user_id):
    """Изменение статуса активности пользователя"""
    try:
        data = request.get_json()

        user = User.query.get(uuid.UUID(user_id))
        if not user:
            return jsonify({'error': 'Пользователь не найден'}), 404

        if 'is_active' not in data:
            return jsonify({'error': 'Требуется поле is_active'}), 400

        user.is_active = data['is_active']
        user.updated_at = datetime.utcnow()
        db.session.commit()

        return jsonify({
            'message': 'Статус пользователя обновлен',
            'user': {
                'id': str(user.id),
                'email': user.email,
                'full_name': user.full_name,
                'is_active': user.is_active
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@bp.route('/users/<string:user_id>', methods=['DELETE'])
@admin_required
def delete_user(user_id):
    """Удаление пользователя (мягкое удаление)"""
    try:
        user = User.query.get(uuid.UUID(user_id))
        if not user:
            return jsonify({'error': 'Пользователь не найден'}), 404

        # Нельзя удалить самого себя
        admin_id = get_jwt_identity()
        if str(user.id) == admin_id:
            return jsonify({'error': 'Нельзя удалить собственный аккаунт'}), 400

        # Мягкое удаление
        user.is_active = False
        user.email = f'{user.email}_deleted_{datetime.utcnow().timestamp()}'
        user.updated_at = datetime.utcnow()
        db.session.commit()

        return jsonify({'message': 'Пользователь деактивирован'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@bp.route('/results/<string:result_id>/interpretation', methods=['GET'])
@admin_required
def get_result_interpretation(result_id):
    """Получение детальной информации о результате для интерпретации"""
    try:
        result = QuestionnaireResult.query.get(uuid.UUID(result_id))
        if not result:
            return jsonify({'error': 'Результат не найден'}), 404

        # Получаем детальные ответы
        detailed_answers = []
        for i in range(1, 10):  # Для PHQ-9
            question_key = str(i)
            if question_key in result.answers:
                # В реальном приложении здесь были бы тексты вопросов
                detailed_answers.append({
                    'question_number': i,
                    'question_text': f'Вопрос {i} PHQ-9',
                    'answer_value': result.answers[question_key],
                    'answer_text': {
                        '0': 'Ни разу',
                        '1': 'Несколько дней',
                        '2': 'Более половины дней',
                        '3': 'Почти каждый день'
                    }.get(str(result.answers[question_key]), 'Неизвестно')
                })

        return jsonify({
            'result': {
                'id': str(result.id),
                'user': {
                    'id': str(result.user_rel.id),
                    'full_name': result.user_rel.full_name,
                    'email': result.user_rel.email,
                    'telegram_username': result.user_rel.telegram_username
                },
                'questionnaire': {
                    'name': result.questionnaire.name,
                    'code': result.questionnaire.code
                },
                'total_score': result.total_score,
                'severity': result.severity,
                'answers': detailed_answers,
                'has_suicidal_risk': result.answers.get('9', 0) > 0,
                'created_at': result.created_at.isoformat(),
                'metadata': result.result_metadata
            }
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400