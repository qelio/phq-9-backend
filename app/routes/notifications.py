# app/routes/notifications.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
import uuid
from datetime import datetime, timedelta
from app import db
from app.models import QuestionnaireResult, User

bp = Blueprint('notifications', __name__)


@bp.route('/notifications', methods=['GET'])
@jwt_required()
def get_notifications():
    """Получение уведомлений пользователя"""
    try:
        user_id = get_jwt_identity()

        # Уведомления о новых интерпретациях (последние 30 дней)
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)

        interpreted_results = QuestionnaireResult.query.filter(
            QuestionnaireResult.user_id == uuid.UUID(user_id),
            QuestionnaireResult.is_interpreted == True,
            QuestionnaireResult.interpretation_date >= thirty_days_ago
        ).order_by(QuestionnaireResult.interpretation_date.desc()).limit(20).all()

        notifications = []

        for result in interpreted_results:
            notifications.append({
                'id': str(result.id),
                'type': 'interpretation',
                'title': 'Новая интерпретация',
                'message': f'Ваш тест "{result.questionnaire.name}" от '
                           f'{result.created_at.strftime("%d.%m.%Y")} '
                           f'был интерпретирован администратором',
                'data': {
                    'result_id': str(result.id),
                    'questionnaire_name': result.questionnaire.name,
                    'interpretation_date': result.interpretation_date.isoformat()
                },
                'created_at': result.interpretation_date.isoformat(),
                'read': False,
                'priority': 'high' if result.has_suicidal_risk else 'medium'
            })

        return jsonify({
            'notifications': notifications,
            'unread_count': len([n for n in notifications if not n['read']])
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/notifications/<string:notification_id>/read', methods=['POST'])
@jwt_required()
def mark_notification_read(notification_id):
    """Отметить уведомление как прочитанное"""
    try:
        # В реальном приложении здесь была бы отдельная таблица уведомлений
        # Для простоты просто возвращаем успех
        return jsonify({
            'message': 'Уведомление отмечено как прочитанное',
            'notification_id': notification_id
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400


@bp.route('/notifications/count', methods=['GET'])
@jwt_required()
def get_unread_count():
    """Получение количества непрочитанных уведомлений"""
    try:
        user_id = get_jwt_identity()

        # Считаем непрочитанные интерпретации за последние 30 дней
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)

        count = QuestionnaireResult.query.filter(
            QuestionnaireResult.user_id == uuid.UUID(user_id),
            QuestionnaireResult.is_interpreted == True,
            QuestionnaireResult.interpretation_date >= thirty_days_ago
        ).count()

        return jsonify({'unread_count': count}), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 400