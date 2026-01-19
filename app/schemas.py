# app/schemas.py
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Any
from datetime import date
from enum import Enum
import re
from datetime import datetime


class PHQ9Severity(str, Enum):
    MINIMAL = "Minimal or none"
    MILD = "Mild"
    MODERATE = "Moderate"
    MODERATELY_SEVERE = "Moderately severe"
    SEVERE = "Severe"


@dataclass
class AnswerSchema:
    question_id: str
    value: int

    @classmethod
    def from_dict(cls, data: dict):
        """Создать AnswerSchema из словаря"""
        return cls(
            question_id=data.get('question_id'),
            value=data.get('value')
        )


@dataclass
class QuestionnaireSubmit:
    questionnaire_code: str
    answers: List[AnswerSchema]
    client_type: str = 'web'

    def __post_init__(self):
        if self.client_type not in ['web', 'mobile', 'telegram']:
            raise ValueError("Invalid client type. Must be 'web', 'mobile', or 'telegram'")

    @classmethod
    def from_dict(cls, data: dict):
        """Создать QuestionnaireSubmit из словаря"""
        answers_data = data.get('answers', [])
        answers = [AnswerSchema.from_dict(answer) for answer in answers_data]

        return cls(
            questionnaire_code=data.get('questionnaire_code'),
            answers=answers,
            client_type=data.get('client_type', 'web')
        )

@dataclass
class UserCreate:
    email: str
    password: str
    full_name: Optional[str] = None
    phone: Optional[str] = None
    telegram_username: Optional[str] = None

    def __post_init__(self):
        # Валидация email
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_regex, self.email):
            raise ValueError("Invalid email format")

        # Валидация пароля
        if len(self.password) < 6:
            raise ValueError("Password must be at least 6 characters long")

        # Валидация телефона (если указан)
        if self.phone:
            phone_regex = r'^\+?[1-9]\d{1,14}$'
            if not re.match(phone_regex, self.phone):
                raise ValueError("Invalid phone number format")


@dataclass
class UserLogin:
    email: str
    password: str

    def __post_init__(self):
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_regex, self.email):
            raise ValueError("Invalid email format")


@dataclass
class TelegramLinkRequest:
    telegram_username: str
    verification_code: str

    def __post_init__(self):
        # Telegram username должен начинаться с @ и содержать только буквы, цифры и подчеркивания
        if not self.telegram_username.startswith('@'):
            raise ValueError("Telegram username must start with @")
        if not re.match(r'^@[a-zA-Z0-9_]{5,}$', self.telegram_username):
            raise ValueError("Invalid Telegram username format")



# schemas.py
@dataclass
class InterpretationCreate:
    comment: str
    recommendations: Optional[str] = None
    status: str = 'completed'

    def __post_init__(self):
        if self.status not in ['pending', 'reviewed', 'completed']:
            raise ValueError("Invalid status. Must be 'pending', 'reviewed', or 'completed'")


@dataclass
class PHQ9Result:
    total_score: int
    severity: PHQ9Severity
    interpretation: str
    recommendations: Dict[str, Any]
    has_suicidal_risk: bool

    def __post_init__(self):
        if self.total_score < 0 or self.total_score > 27:
            raise ValueError("Total score must be between 0 and 27")


# Утилиты для создания объектов из словарей
class SchemaFactory:
    @staticmethod
    def create_user_create(data: dict) -> UserCreate:
        """Создать объект UserCreate из словаря"""
        return UserCreate(**data)

    @staticmethod
    def create_questionnaire_submit(data: dict) -> QuestionnaireSubmit:
        """Создать объект QuestionnaireSubmit из словаря"""
        answers_data = data.get('answers', [])
        answers = [AnswerSchema(**answer) for answer in answers_data]

        return QuestionnaireSubmit(
            questionnaire_code=data.get('questionnaire_code'),
            answers=answers,
            client_type=data.get('client_type', 'web')
        )

    @staticmethod
    def create_interpretation_create(data: dict) -> InterpretationCreate:
        """Создать объект InterpretationCreate из словаря"""
        return InterpretationCreate(**data)