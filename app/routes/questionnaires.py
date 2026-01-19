# app/routes/questionnaires.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
import uuid
from app import db
from app.models import Questionnaire, Question
from app.schemas import QuestionnaireSubmit

bp = Blueprint('questionnaires', __name__)


@bp.route('/available', methods=['GET'])
@jwt_required()
def get_available_questionnaires():
    """Получение списка доступных опросников"""
    try:
        questionnaires = Questionnaire.query.filter_by(is_active=True).all()

        result = []
        for q in questionnaires:
            result.append({
                'id': str(q.id),
                'code': q.code,
                'name': q.name,
                'description': q.description,
                'version': q.version,
                'question_count': len(q.questions)
            })

        return jsonify({'questionnaires': result}), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/<string:questionnaire_code>', methods=['GET'])
@jwt_required()
def get_questionnaire(questionnaire_code):
    """Получение конкретного опросника с вопросами"""
    try:
        questionnaire = Questionnaire.query.filter_by(
            code=questionnaire_code,
            is_active=True
        ).first()

        if not questionnaire:
            return jsonify({'error': 'Опросник не найден'}), 404

        questions = Question.query.filter_by(
            questionnaire_id=questionnaire.id,
            is_active=True
        ).order_by(Question.question_number).all()

        questions_data = []
        for q in questions:
            questions_data.append({
                'id': str(q.id),
                'question_number': q.question_number,
                'question_text': q.question_text,
                'options': q.options,
                'weight': q.weight
            })

        return jsonify({
            'questionnaire': {
                'id': str(questionnaire.id),
                'code': questionnaire.code,
                'name': questionnaire.name,
                'description': questionnaire.description,
                'questions': questions_data
            }
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/phq9/questions', methods=['GET'])
@jwt_required()
def get_phq9_questions():
    """Специальный endpoint для PHQ-9 с русскими вопросами"""
    try:
        # Вопросы PHQ-9 на русском
        phq9_questions = [
            {
                "id": "phq9_q1",
                "question_number": 1,
                "question_text": "Мало интереса или удовольствия от выполнения дел?",
                "options": {
                    "0": "Ни разу",
                    "1": "Несколько дней",
                    "2": "Более половины дней",
                    "3": "Почти каждый день"
                },
                "weight": {"0": 0, "1": 1, "2": 2, "3": 3}
            },
            {
                "id": "phq9_q2",
                "question_number": 2,
                "question_text": "Подавленность, депрессия или безнадёжность?",
                "options": {
                    "0": "Ни разу",
                    "1": "Несколько дней",
                    "2": "Более половины дней",
                    "3": "Почти каждый день"
                },
                "weight": {"0": 0, "1": 1, "2": 2, "3": 3}
            },
            {
                "id": "phq9_q3",
                "question_number": 3,
                "question_text": "Проблемы с засыпанием, сном или слишком долгий сон?",
                "options": {
                    "0": "Ни разу",
                    "1": "Несколько дней",
                    "2": "Более половины дней",
                    "3": "Почти каждый день"
                },
                "weight": {"0": 0, "1": 1, "2": 2, "3": 3}
            },
            {
                "id": "phq9_q4",
                "question_number": 4,
                "question_text": "Чувство усталости или недостаток энергии?",
                "options": {
                    "0": "Ни разу",
                    "1": "Несколько дней",
                    "2": "Более половины дней",
                    "3": "Почти каждый день"
                },
                "weight": {"0": 0, "1": 1, "2": 2, "3": 3}
            },
            {
                "id": "phq9_q5",
                "question_number": 5,
                "question_text": "Плохой аппетит или переедание?",
                "options": {
                    "0": "Ни разу",
                    "1": "Несколько дней",
                    "2": "Более половины дней",
                    "3": "Почти каждый день"
                },
                "weight": {"0": 0, "1": 1, "2": 2, "3": 3}
            },
            {
                "id": "phq9_q6",
                "question_number": 6,
                "question_text": "Чувство неполноценности - или что вы неудачник, или подвели себя или свою семью?",
                "options": {
                    "0": "Ни разу",
                    "1": "Несколько дней",
                    "2": "Более половины дней",
                    "3": "Почти каждый день"
                },
                "weight": {"0": 0, "1": 1, "2": 2, "3": 3}
            },
            {
                "id": "phq9_q7",
                "question_number": 7,
                "question_text": "Проблемы с концентрацией внимания на вещах, таких как чтение газеты или просмотр телевизора?",
                "options": {
                    "0": "Ни разу",
                    "1": "Несколько дней",
                    "2": "Более половины дней",
                    "3": "Почти каждый день"
                },
                "weight": {"0": 0, "1": 1, "2": 2, "3": 3}
            },
            {
                "id": "phq9_q8",
                "question_number": 8,
                "question_text": "Двигаетесь или говорите так медленно, что другие люди могли это заметить? Или наоборот - так беспокойны или суетливы, что двигаетесь намного больше, чем обычно?",
                "options": {
                    "0": "Ни разу",
                    "1": "Несколько дней",
                    "2": "Более половины дней",
                    "3": "Почти каждый день"
                },
                "weight": {"0": 0, "1": 1, "2": 2, "3": 3}
            },
            {
                "id": "phq9_q9",
                "question_number": 9,
                "question_text": "Мысли о том, что вам лучше было бы умереть, или о том, чтобы каким-либо образом причинить себе вред?",
                "options": {
                    "0": "Ни разу",
                    "1": "Несколько дней",
                    "2": "Более половины дней",
                    "3": "Почти каждый день"
                },
                "weight": {"0": 0, "1": 1, "2": 2, "3": 3}
            }
        ]

        return jsonify({
            'questionnaire': {
                'code': 'phq9',
                'name': 'PHQ-9 (Оценка депрессии)',
                'description': 'Опросник для оценки степени тяжести депрессии',
                'questions': phq9_questions
            }
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400