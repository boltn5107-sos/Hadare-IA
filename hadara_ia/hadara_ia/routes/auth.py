from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from models import ROLE_ADMIN, ROLE_DAHIRA_MANAGER, ROLE_VOLUNTEER, User

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/connexion", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user and user.active and user.check_password(password):
            session["user_id"] = user.id
            session["name"] = user.name
            session["role"] = user.role

            if user.role == ROLE_ADMIN:
                return redirect(url_for("admin.dashboard"))
            elif user.role == ROLE_VOLUNTEER:
                return redirect(url_for("benevole.espace"))
            elif user.role == ROLE_DAHIRA_MANAGER:
                return redirect(url_for("main.ma_dahira"))
            return redirect(url_for("main.accueil"))

        if user and not user.active:
            flash("Ce compte a été désactivé. Contactez un administrateur.", "error")
        else:
            flash("Identifiants incorrects.", "error")

    return render_template("login.html")


@auth_bp.route("/deconnexion")
def logout():
    session.clear()
    return redirect(url_for("main.accueil"))
