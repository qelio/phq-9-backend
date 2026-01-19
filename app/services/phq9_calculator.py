# app/services/phq9_calculator.py
from typing import Dict, List, Any
from app.schemas import PHQ9Severity, PHQ9Result


class PHQ9Calculator:
    """Сервис для расчета результатов PHQ-9"""

    # Критерии тяжести по баллам
    SEVERITY_THRESHOLDS = {
        0: PHQ9Severity.MINIMAL,
        5: PHQ9Severity.MILD,
        10: PHQ9Severity.MODERATE,
        15: PHQ9Severity.MODERATELY_SEVERE,
        20: PHQ9Severity.SEVERE
    }

    # Рекомендации по ведению
    MANAGEMENT_RECOMMENDATIONS = {
        PHQ9Severity.MINIMAL: {
            "title": "Минимальная или отсутствует",
            "recommendation": "Мониторинг; лечение может не требоваться",
            "action": "Повторить тест через 2-4 недели"
        },
        PHQ9Severity.MILD: {
            "title": "Лёгкая",
            "recommendation": "Использовать клиническое суждение (длительность симптомов, функциональные нарушения) для определения необходимости лечения",
            "action": "Рассмотреть психотерапию или наблюдение"
        },
        PHQ9Severity.MODERATE: {
            "title": "Умеренная",
            "recommendation": "Активное лечение рекомендуется",
            "action": "Рассмотреть психотерапию и/или медикаментозное лечение"
        },
        PHQ9Severity.MODERATELY_SEVERE: {
            "title": "Умеренно тяжёлая",
            "recommendation": "Требует активного лечения психотерапией, лекарствами или их комбинацией",
            "action": "Назначить лечение, рассмотреть направление к психиатру"
        },
        PHQ9Severity.SEVERE: {
            "title": "Тяжёлая",
            "recommendation": "Требует срочного активного лечения",
            "action": "Немедленное лечение, возможна госпитализация"
        }
    }

    @classmethod
    def calculate(cls, answers: List[Dict[str, int]]) -> PHQ9Result:
        """Рассчитать результат PHQ-9 на основе ответов"""

        # Суммируем баллы
        total_score = sum(answer['value'] for answer in answers)

        # Определяем тяжесть
        severity = cls._get_severity(total_score)

        # Проверяем суицидальный риск (вопрос 9)
        has_suicidal_risk = False
        if len(answers) >= 9:
            question_9_score = answers[8]['value']  # Индекс 8 для 9-го вопроса
            has_suicidal_risk = question_9_score > 0

        # Формируем интерпретацию
        interpretation = cls._generate_interpretation(total_score, severity, has_suicidal_risk)

        return PHQ9Result(
            total_score=total_score,
            severity=severity,
            interpretation=interpretation,
            recommendations=cls.MANAGEMENT_RECOMMENDATIONS[severity],
            has_suicidal_risk=has_suicidal_risk
        )

    @classmethod
    def _get_severity(cls, score: int) -> PHQ9Severity:
        """Определить степень тяжести по баллу"""
        for threshold in sorted(cls.SEVERITY_THRESHOLDS.keys(), reverse=True):
            if score >= threshold:
                return cls.SEVERITY_THRESHOLDS[threshold]
        return PHQ9Severity.MINIMAL

    @classmethod
    def _generate_interpretation(cls, score: int, severity: PHQ9Severity, has_suicidal_risk: bool) -> str:
        """Сгенерировать текстовую интерпретацию"""

        interpretation = f"Общий балл: {score}. {severity.value}.\n"

        # Добавляем рекомендации
        rec = cls.MANAGEMENT_RECOMMENDATIONS[severity]
        interpretation += f"Рекомендации: {rec['recommendation']}\n"

        # Предупреждение о суицидальном риске
        if has_suicidal_risk:
            interpretation += "\n⚠️ **КРИТИЧЕСКОЕ ПРЕДУПРЕЖДЕНИЕ**\n"
            interpretation += "Пациент положительно ответил на вопрос о суицидальных мыслях.\n"
            interpretation += "Требуется немедленная оценка суицидального риска!\n"
            interpretation += "Исключить биполярное расстройство, нормальную реакцию горя и медицинские причины депрессии."

        interpretation += "\n\nПримечание: Окончательный диагноз должен быть установлен "
        interpretation += "с помощью клинического интервью и обследования психического статуса, "
        interpretation += "включая оценку уровня дистресса и функциональных нарушений пациента."

        return interpretation