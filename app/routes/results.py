# app/routes/results.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
import uuid
from datetime import datetime
from app import db
from app.models import QuestionnaireResult, Questionnaire, User
from app.schemas import QuestionnaireSubmit
from app.services.phq9_calculator import PHQ9Calculator

bp = Blueprint('results', __name__)


@bp.route('/submit', methods=['POST'])
@jwt_required()
def submit_questionnaire():
    """Отправка результатов опросника"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        print(data)
        # Используем фабричный метод
        schema = QuestionnaireSubmit.from_dict(data)
        print(schema)

        # Валидация каждого ответа
        for answer in schema.answers:
            if not isinstance(answer.value, int):
                raise ValueError("Value must be an integer")
            if answer.value < 0 or answer.value > 3:
                raise ValueError("Value must be between 0 and 3")

        # Получаем опросник
        questionnaire = Questionnaire.query.filter_by(
            code=schema.questionnaire_code
        ).first()

        if not questionnaire:
            return jsonify({'error': 'Опросник не найден'}), 404

        # В зависимости от типа опросника используем соответствующий калькулятор
        if schema.questionnaire_code == 'phq9':
            # Конвертируем ответы для PHQ9 калькулятора
            answers_for_calc = [
                {'value': answer.value} for answer in schema.answers
            ]

            # Рассчитываем результат
            result = PHQ9Calculator.calculate(answers_for_calc)

            # Сохраняем результат в базе
            questionnaire_result = QuestionnaireResult(
                id=uuid.uuid4(),
                user_id=user_id,
                questionnaire_id=questionnaire.id,
                total_score=result.total_score,
                answers={str(i): answer.value for i, answer in enumerate(schema.answers, 1)},
                severity=result.severity.value,
                interpretation=result.interpretation,
                result_metadata={
                    'client_type': schema.client_type,
                    'ip': request.remote_addr,
                    'user_agent': request.user_agent.string
                }
            )

            db.session.add(questionnaire_result)
            db.session.commit()

            return jsonify({
                'message': 'Результаты сохранены',
                'result_id': str(questionnaire_result.id),
                'total_score': result.total_score,
                'severity': result.severity.value,
                'interpretation': result.interpretation,
                'recommendations': result.recommendations,
                'has_suicidal_risk': result.has_suicidal_risk,
                'requires_interpretation': result.has_suicidal_risk or result.total_score >= 10,
                'created_at': questionnaire_result.created_at.isoformat()
            }), 201

        else:
            # Для других опросников можно добавить аналогичную логику
            return jsonify({'error': 'Данный опросник пока не поддерживается'}), 400

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@bp.route('/history', methods=['GET'])
@jwt_required()
def get_results_history():
    """Получение истории прохождения опросников"""
    try:
        user_id = get_jwt_identity()
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)

        query = QuestionnaireResult.query.filter_by(user_id=uuid.UUID(user_id))
        results = query.order_by(QuestionnaireResult.created_at.desc()) \
            .paginate(page=page, per_page=per_page, error_out=False)

        results_list = []
        for result in results.items:
            results_list.append({
                'id': str(result.id),
                'questionnaire_code': result.questionnaire.code,
                'questionnaire_name': result.questionnaire.name,
                'total_score': result.total_score,
                'severity': result.severity,
                'is_interpreted': result.is_interpreted,
                'interpretation_comment': result.interpretation_comment,
                'created_at': result.created_at.isoformat()
            })

        return jsonify({
            'results': results_list,
            'total': results.total,
            'page': results.page,
            'per_page': results.per_page,
            'pages': results.pages
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/<string:result_id>', methods=['GET'])
@jwt_required()
def get_result(result_id):
    """Получение детальной информации о результате"""
    try:
        user_id = get_jwt_identity()

        result = QuestionnaireResult.query.get(uuid.UUID(result_id))
        if not result:
            return jsonify({'error': 'Результат не найден'}), 404

        # Проверяем права доступа
        if str(result.user_id) != user_id:
            user = User.query.get(uuid.UUID(user_id))
            if not user.is_admin:
                return jsonify({'error': 'Доступ запрещен'}), 403

        return jsonify({
            'id': str(result.id),
            'questionnaire': {
                'code': result.questionnaire.code,
                'name': result.questionnaire.name,
                'description': result.questionnaire.description
            },
            'user': {
                'id': str(result.user_rel.id),
                'full_name': result.user_rel.full_name
            },
            'total_score': result.total_score,
            'answers': result.answers,
            'severity': result.severity,
            'interpretation': result.interpretation,
            'is_interpreted': result.is_interpreted,
            'interpretation_comment': result.interpretation_comment,
            'interpretation_date': result.interpretation_date.isoformat() if result.interpretation_date else None,
            'metadata': result.result_metadata,
            'created_at': result.created_at.isoformat()
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/<string:result_id>/request-interpretation', methods=['POST'])
@jwt_required()
def request_interpretation(result_id):
    """Запрос интерпретации результата администратором"""
    try:
        user_id = get_jwt_identity()

        result = QuestionnaireResult.query.get(uuid.UUID(result_id))
        if not result:
            return jsonify({'error': 'Результат не найден'}), 404

        # Проверяем, что пользователь владелец результата
        if str(result.user_id) != user_id:
            return jsonify({'error': 'Доступ запрещен'}), 403

        # Проверяем, не запрашивалась ли уже интерпретация
        if result.is_interpreted:
            return jsonify({'error': 'Интерпретация уже выполнена'}), 400

        # Здесь можно добавить логику уведомления администраторов
        # Например, отправку email или сообщение в Telegram

        return jsonify({
            'message': 'Запрос на интерпретацию отправлен администраторам',
            'result_id': str(result.id),
            'requires_attention': result.total_score >= 10 or result.answers.get('9', 0) > 0
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400