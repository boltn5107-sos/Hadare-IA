from flask import Flask, render_template, session

from config import Config
from models import db


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)

    # --- Blueprints ------------------------------------------------------
    from routes.main import main_bp
    from routes.assistant import assistant_bp
    from routes.carte import carte_bp
    from routes.programme import programme_bp
    from routes.assistance import assistance_bp
    from routes.benevole import benevole_bp
    from routes.admin import admin_bp
    from routes.auth import auth_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(assistant_bp)
    app.register_blueprint(carte_bp)
    app.register_blueprint(programme_bp)
    app.register_blueprint(assistance_bp)
    app.register_blueprint(benevole_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(auth_bp)

    @app.context_processor
    def inject_user():
        return {
            "current_user_role": session.get("role"),
            "current_user_name": session.get("name"),
        }

    @app.errorhandler(404)
    def not_found(e):
        return render_template("404.html"), 404

    with app.app_context():
        db.create_all()

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True, port=5000)
