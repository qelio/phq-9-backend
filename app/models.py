# app/models.py
import uuid
from datetime import datetime
from app import db
from sqlalchemy.dialects.postgresql import UUID, JSONB


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username = db.Column(db.String(50), unique=True, nullable=True)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(100))
    phone = db.Column(db.String(20))
    date_of_birth = db.Column(db.Date)
    gender = db.Column(db.String(10))
    telegram_username = db.Column(db.String(50), unique=True)
    telegram_chat_id = db.Column(db.BigInteger)
    is_active = db.Column(db.Boolean, default=True)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # ИСПРАВЛЕНО: явно указываем foreign_keys для results
    results = db.relationship(
        'QuestionnaireResult',
        foreign_keys='QuestionnaireResult.user_id',  # Указываем конкретный внешний ключ
        backref='user_rel',  # Меняем имя backref для ясности
        lazy=True
    )

    # ИСПРАВЛЕНО: явно указываем foreign_keys для interpretations
    interpretations = db.relationship(
        'Interpretation',
        foreign_keys='Interpretation.admin_id',
        backref='admin_rel',
        lazy=True
    )

    # Добавляем связь для результатов, которые пользователь интерпретировал
    interpreted_results = db.relationship(
        'QuestionnaireResult',
        foreign_keys='QuestionnaireResult.interpreted_by',
        backref='interpreter',
        lazy=True
    )

    @classmethod
    def get_by_telegram_username(cls, telegram_username):
        """Получить пользователя по Telegram username"""
        if not telegram_username.startswith('@'):
            telegram_username = f'@{telegram_username}'
        return cls.query.filter_by(telegram_username=telegram_username).first()

    def can_use_telegram_bot(self):
        """Проверка, может ли пользователь использовать Telegram бота"""
        return (
                self.is_active and
                self.telegram_username and
                self.telegram_chat_id
        )


class Questionnaire(db.Model):
    __tablename__ = 'questionnaires'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    version = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    questions = db.relationship('Question', backref='questionnaire', lazy=True)
    results = db.relationship('QuestionnaireResult', backref='questionnaire', lazy=True)


class Question(db.Model):
    __tablename__ = 'questions'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    questionnaire_id = db.Column(UUID(as_uuid=True), db.ForeignKey('questionnaires.id'), nullable=False)
    question_number = db.Column(db.Integer, nullable=False)
    question_text = db.Column(db.Text, nullable=False)
    options = db.Column(JSONB, nullable=False)  # {"0": "Not at all", "1": "Several days"}
    weight = db.Column(JSONB, nullable=False)  # {"0": 0, "1": 1, "2": 2, "3": 3}
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class QuestionnaireResult(db.Model):
    __tablename__ = 'questionnaire_results'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'), nullable=False)
    questionnaire_id = db.Column(UUID(as_uuid=True), db.ForeignKey('questionnaires.id'), nullable=False)
    total_score = db.Column(db.Integer, nullable=False)
    answers = db.Column(JSONB, nullable=False)
    severity = db.Column(db.String(50))
    interpretation = db.Column(db.Text)
    is_interpreted = db.Column(db.Boolean, default=False)
    interpreted_by = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'), nullable=True)  # nullable=True
    interpretation_comment = db.Column(db.Text)
    interpretation_date = db.Column(db.DateTime)
    result_metadata = db.Column(JSONB, name='metadata')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # ИСПРАВЛЕНО: явно указываем foreign_keys
    interpretation_rel = db.relationship(
        'Interpretation',
        foreign_keys='Interpretation.result_id',
        backref='result_rel',
        uselist=False
    )


class Interpretation(db.Model):
    __tablename__ = 'interpretations'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    result_id = db.Column(UUID(as_uuid=True), db.ForeignKey('questionnaire_results.id'), nullable=False)
    admin_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'), nullable=False)
    comment = db.Column(db.Text, nullable=False)
    recommendations = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class UserSession(db.Model):
    __tablename__ = 'user_sessions'

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'), nullable=False)
    jti = db.Column(db.String(255), unique=True, nullable=False)
    token_type = db.Column(db.String(10), nullable=False)
    revoked = db.Column(db.Boolean, default=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Простая связь без ambiguity
    user = db.relationship('User', backref='sessions', lazy=True)