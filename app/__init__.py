from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from config import Config

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
cors = CORS()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Инициализация расширений
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": app.config['CORS_ORIGINS']}})

    # Обработчики ошибок JWT
    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return jsonify({
            'error': 'token_expired',
            'message': 'Срок действия токена истёк'
        }), 401

    @jwt.invalid_token_loader
    def invalid_token_callback(error):
        return jsonify({
            'error': 'invalid_token',
            'message': 'Неверный токен'
        }), 401

    @jwt.unauthorized_loader
    def missing_token_callback(error):
        return jsonify({
            'error': 'authorization_required',
            'message': 'Требуется авторизация'
        }), 401

    # Регистрация маршрутов
    from app.routes import auth, questionnaires, results, admin
    app.register_blueprint(auth.bp, url_prefix='/api/auth')
    app.register_blueprint(questionnaires.bp, url_prefix='/api/questionnaires')
    app.register_blueprint(results.bp, url_prefix='/api/results')
    app.register_blueprint(admin.bp, url_prefix='/api/admin')
    from app.routes.profile import bp as profile_bp
    app.register_blueprint(profile_bp, url_prefix='/api/profile')

    from app.routes.notifications import bp as notifications_bp
    app.register_blueprint(notifications_bp, url_prefix='/api/notifications')

    from app.routes.telegram import bp as telegram_bp
    app.register_blueprint(telegram_bp, url_prefix='/api/telegram')

    return app