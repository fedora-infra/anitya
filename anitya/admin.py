# -*- coding: utf-8 -*-

"""Module anitya.admin"""

import logging
from math import ceil

import flask
from dateutil import parser
from sqlalchemy import func, select
from sqlalchemy.orm.exc import NoResultFound

import anitya
import anitya.forms
from anitya.db import db, models
from anitya.lib import utilities
from anitya.ui import login_required, ui_blueprint

_log = logging.getLogger(__name__)


def is_admin(user=None):
    """Check if the provided user, or the user logged in are recognized
    as being admins.
    """
    user = user or flask.g.user
    if user.is_authenticated:
        return user.is_admin
    return False


@ui_blueprint.route("/distro/<distro_name>/edit", methods=["GET", "POST"])
@login_required
def edit_distro(distro_name):
    """Edit distribution"""
    distro = models.Distro.by_name(db.session, distro_name)
    if not distro:
        flask.abort(404)

    if not is_admin():
        flask.abort(401)

    form = anitya.forms.DistroForm(obj=distro)

    if form.validate_on_submit():
        name = form.name.data

        if name != distro.name:
            utilities.publish_message(
                distro=distro.__json__(),
                topic="distro.edit",
                message=dict(agent=flask.g.user.username, old=distro.name, new=name),
            )

            distro.name = name

            db.session.add(distro)
            db.session.commit()
            message = "Distribution edited"
            flask.flash(message)
        return flask.redirect(flask.url_for("anitya_ui.distros"))

    return flask.render_template(
        "distro_add_edit.html",
        context="Edit",
        current="distros",
        distro=distro,
        form=form,
    )


@ui_blueprint.route("/distro/<distro_name>/delete", methods=["GET", "POST"])
@login_required
def delete_distro(distro_name):
    """Delete a distro"""

    distro = models.Distro.by_name(db.session, distro_name)
    if not distro:
        flask.abort(404)

    if not is_admin():
        flask.abort(401)

    form = anitya.forms.ConfirmationForm()

    if form.validate_on_submit():
        utilities.publish_message(
            distro=distro.__json__(),
            topic="distro.remove",
            message=dict(agent=flask.g.user.username, distro=distro.name),
        )

        db.session.delete(distro)
        db.session.commit()
        flask.flash(f"Distro {distro_name} has been removed")
        return flask.redirect(flask.url_for("anitya_ui.distros"))

    return flask.render_template(
        "distro_delete.html", current="distros", distro=distro, form=form
    )


@ui_blueprint.route("/project/<project_id>/delete", methods=["GET", "POST"])
@login_required
def delete_project(project_id):
    """Delete project"""
    project = models.Project.get(db.session, project_id)
    if not project:
        flask.abort(404)

    if not is_admin():
        flask.abort(401)

    project_name = project.name

    form = anitya.forms.ConfirmationForm()
    confirm = flask.request.form.get("confirm", False)

    if form.validate_on_submit():
        if confirm:
            utilities.publish_message(
                project=project.__json__(),
                topic="project.remove",
                message=dict(agent=flask.g.user.username, project=project.name),
            )

            for version in project.versions_obj:
                db.session.delete(version)

            db.session.delete(project)
            db.session.commit()
            flask.flash(f"Project {project_name} has been removed")
            return flask.redirect(flask.url_for("anitya_ui.projects"))
        else:
            return flask.redirect(
                flask.url_for("anitya_ui.project", project_id=project.id)
            )

    return flask.render_template(
        "project_delete.html", current="projects", project=project, form=form
    )


@ui_blueprint.route(
    "/project/<project_id>/archive/set/<state>", methods=["GET", "POST"]
)
@login_required
def set_project_archive_state(project_id, state):
    """Set project archive state"""
    if not is_admin():
        flask.abort(401)

    if state not in ("true", "false"):
        flask.abort(422)

    project = models.Project.get(db.session, project_id)
    archive = False
    if state == "true":
        archive = True

    if not project:
        flask.abort(404)

    form = anitya.forms.ConfirmationForm()
    confirm = flask.request.form.get("confirm", False)

    if form.validate_on_submit():
        if confirm:
            try:
                utilities.edit_project(
                    db.session,
                    project=project,
                    name=project.name,
                    homepage=project.homepage,
                    backend=project.backend,
                    version_scheme=project.version_scheme,
                    version_pattern=project.version_pattern,
                    version_url=project.version_url,
                    version_prefix=project.version_prefix,
                    pre_release_filter=project.pre_release_filter,
                    version_filter=project.version_filter,
                    regex=project.regex,
                    insecure=project.insecure,
                    releases_only=project.releases_only,
                    archived=archive,
                    user_id=flask.g.user.username,
                )
                if bool(archive):
                    flask.flash(f"Project '{project.name}' archived")
                else:
                    flask.flash(f"Project '{project.name}' is no longer archived")
            except anitya.lib.exceptions.AnityaException as err:
                flask.flash(str(err), "errors")

        return flask.redirect(flask.url_for("anitya_ui.project", project_id=project.id))

    return flask.render_template(
        "project_archive.html",
        current="projects",
        project=project,
        form=form,
        archive=archive,
    )


@ui_blueprint.route(
    "/project/<project_id>/delete/<distro_name>/<path:pkg_name>",
    methods=["GET", "POST"],
)
@login_required
def delete_project_mapping(project_id, distro_name, pkg_name):
    """Delete project mapping"""
    project = models.Project.get(db.session, project_id)
    if not project:
        flask.abort(404)

    distro = models.Distro.get(db.session, distro_name)
    if not distro:
        flask.abort(404)

    package = models.Packages.get(db.session, project.id, distro.name, pkg_name)
    if not package:
        flask.abort(404)

    if not is_admin():
        flask.abort(401)

    form = anitya.forms.ConfirmationForm()
    confirm = flask.request.form.get("confirm", False)

    if form.validate_on_submit():
        if confirm:
            utilities.publish_message(
                project=project.__json__(),
                topic="project.map.remove",
                message=dict(
                    agent=flask.g.user.username,
                    project=project.name,
                    distro=distro.name,
                ),
            )

            db.session.delete(package)
            db.session.commit()

            flask.flash(f"Mapping for {project.name} has been removed")
        return flask.redirect(flask.url_for("anitya_ui.project", project_id=project.id))

    return flask.render_template(
        "regex_delete.html",
        current="projects",
        project=project,
        package=package,
        form=form,
    )


@ui_blueprint.route("/project/<project_id>/delete/version", methods=["GET", "POST"])
@login_required
def delete_project_version(project_id):
    """Delect project version"""
    version = flask.request.values.get("version", "")
    project = models.Project.get(db.session, project_id)
    if not project:
        flask.abort(404)

    version_obj = None
    for vers in project.versions_obj:
        if version == vers.version:
            version_obj = vers
            break

    if version_obj is None:
        flask.abort(404, f"Version {version} not found for project {project.name}")

    if not is_admin():
        flask.abort(401)

    form = anitya.forms.ConfirmationForm()
    confirm = flask.request.form.get("confirm", False)

    if form.validate_on_submit():
        if confirm:
            utilities.publish_message(
                project=project.__json__(),
                topic="project.version.remove.v2",
                message=dict(
                    agent=flask.g.user.username,
                    project=project.name,
                    versions=[version],
                ),
            )

            # Delete the record of the version for this project
            db.session.delete(version_obj)
            # Adjust the latest_version if needed
            sorted_versions = project.get_sorted_version_objects()
            if len(sorted_versions) > 1 and sorted_versions[0].version == version:
                project.latest_version = sorted_versions[1].parse()
                db.session.add(project)
            elif len(sorted_versions) == 1 and sorted_versions[0].version == version:
                project.latest_version = None
                db.session.add(project)
            db.session.commit()

            flask.flash(f"Version for {version} has been removed")
        return flask.redirect(flask.url_for("anitya_ui.project", project_id=project.id))

    return flask.render_template(
        "version_delete.html",
        current="projects",
        project=project,
        version=version,
        form=form,
    )


@ui_blueprint.route("/project/<project_id>/delete/versions", methods=["GET", "POST"])
@login_required
def delete_project_versions(project_id):
    """
    Delete all versions on the project.
    """

    project = models.Project.get(db.session, project_id)
    if not project:
        flask.abort(404)

    if not is_admin():
        flask.abort(401)

    form = anitya.forms.ConfirmationForm()
    confirm = flask.request.form.get("confirm", False)

    if form.validate_on_submit():
        if confirm:
            versions = []

            # Delete the versions on this project
            for version in project.versions_obj:
                db.session.delete(version)
                versions.append(str(version))

            project.latest_version = None

            utilities.publish_message(
                project=project.__json__(),
                topic="project.version.remove.v2",
                message=dict(
                    agent=flask.g.user.username,
                    project=project.name,
                    versions=versions,
                ),
            )

            db.session.add(project)
            db.session.commit()

            flask.flash("All versions were removed")
        return flask.redirect(flask.url_for("anitya_ui.project", project_id=project.id))

    return flask.render_template(
        "project_versions_delete.html",
        current="projects",
        project=project,
        form=form,
    )


@ui_blueprint.route("/flags")
@login_required
def browse_flags():
    """Brows flags"""
    if not is_admin():
        flask.abort(401)

    from_date = flask.request.args.get("from_date", None)
    state = flask.request.args.get("state", "open")
    project = flask.request.args.get("project", None)
    flags_for_user = flask.request.args.get("user", None)
    refresh = flask.request.args.get("refresh", False)
    limit = flask.request.args.get("limit", 50)
    page = flask.request.args.get("page", 1)

    try:
        page = int(page)
    except ValueError:
        page = 1

    try:
        limit = int(limit)
    except ValueError:
        limit = 50
        flask.flash("Incorrect limit provided, using default", "errors")

    if from_date:
        try:
            from_date = parser.parse(from_date)
        except (ValueError, TypeError):
            flask.flash("Incorrect from_date provided, using default", "errors")
            from_date = None

    if from_date:
        from_date = from_date.date()

    offset = 0
    if page is not None and limit is not None and limit > 0:
        offset = (page - 1) * limit

    flags = []
    cnt_flags = 0

    try:
        flags = models.ProjectFlag.search(
            db.session,
            project_name=project or None,
            state=state or None,
            from_date=from_date,
            user=flags_for_user or None,
            offset=offset,
            limit=limit,
        )

        cnt_flags = models.ProjectFlag.search(
            db.session,
            project_name=project or None,
            state=state or None,
            from_date=from_date,
            user=flags_for_user or None,
            count=True,
        )
    except Exception as err:
        _log.exception(err)
        flask.flash(err, "errors")

    try:
        total_page = int(ceil(cnt_flags / float(limit)))
    except ZeroDivisionError:
        total_page = 1

    form = anitya.forms.ConfirmationForm()

    return flask.render_template(
        "flags.html",
        current="flags",
        refresh=refresh,
        flags=flags,
        cnt_flags=cnt_flags,
        total_page=total_page,
        form=form,
        page=page,
        project=project or "",
        from_date=from_date or "",
        flags_for_user=flags_for_user or "",
        state=state or "",
    )


@ui_blueprint.route("/flags/<flag_id>/set/<state>", methods=["POST"])
@login_required
def set_flag_state(flag_id, state):
    """Set flag state"""
    if not is_admin():
        flask.abort(401)

    if state not in ("open", "closed"):
        flask.abort(422)

    flag = models.ProjectFlag.get(db.session, flag_id)

    if not flag:
        flask.abort(404)

    form = anitya.forms.ConfirmationForm()

    if form.validate_on_submit():
        try:
            utilities.set_flag_state(
                db.session, flag=flag, state=state, user_id=flask.g.user.username
            )
            flask.flash(f"Flag {flag.id} set to {state}")
        except anitya.lib.exceptions.AnityaException as err:
            flask.flash(str(err), "errors")

    return flask.redirect(flask.url_for("anitya_ui.browse_flags"))


@ui_blueprint.route("/users", methods=["GET"])
@login_required
def browse_users():
    """Browse users"""
    if not is_admin():
        flask.abort(401)

    user_id = flask.request.args.get("user_id", None)
    username = flask.request.args.get("username", None)
    email = flask.request.args.get("email", None)
    admin = flask.request.args.get("admin", None)
    active = flask.request.args.get("active", None)
    limit = flask.request.args.get("limit", 50)
    page = flask.request.args.get("page", 1)

    try:
        page = int(page)
    except ValueError:
        page = 1

    if admin:
        if admin.upper() == "TRUE":
            admin = True
        elif admin.upper() == "FALSE":
            admin = False
        else:
            admin = None

    if active:
        if active.upper() == "TRUE":
            active = True
        elif active.upper() == "FALSE":
            active = False
        else:
            active = None

    try:
        limit = int(limit)
    except ValueError:
        limit = 50
        flask.flash("Incorrect limit provided, using default", "errors")

    offset = 0
    if page is not None and limit is not None and limit > 0:
        offset = (page - 1) * limit

    users = []
    cnt_users = 0
    try:
        users_query = select(models.User)

        if user_id:
            users_query = users_query.filter(models.User.id == user_id)

        if username:
            users_query = users_query.filter(models.User.username == username)

        if email:
            users_query = users_query.filter(models.User.email == email)

        if admin is not None:
            users_query = users_query.filter(models.User.admin == admin)

        if active is not None:
            users_query = users_query.filter(models.User.active == active)

        cnt_users = db.session.scalar(
            select(func.count()).select_from(users_query.subquery())
        )

        if offset > 0:
            users_query = users_query.offset(offset)
        if limit > 0:
            users_query = users_query.limit(limit)

        users = db.session.scalars(users_query).all()

    except Exception as err:
        _log.exception(err)
        flask.flash(err, "errors")

    try:
        total_page = int(ceil(cnt_users / float(limit)))
    except ZeroDivisionError:
        total_page = 1

    form = anitya.forms.ConfirmationForm()

    return flask.render_template(
        "users.html",
        current="users",
        users=users,
        cnt_users=cnt_users,
        total_page=total_page,
        form=form,
        page=page,
        username=username or "",
        email=email or "",
        user_id=user_id or "",
        admin=admin,
        active=active,
    )


@ui_blueprint.route("/users/<user_id>/admin/<state>", methods=["POST"])
@login_required
def set_user_admin_state(user_id, state):
    """Set user admin state"""
    if not is_admin():
        flask.abort(401)

    if state.upper() == "TRUE":
        state = True
    elif state.upper() == "FALSE":
        state = False
    else:
        flask.abort(422)

    try:
        stmt = select(models.User).filter(models.User.id == user_id)
        user = db.session.scalars(stmt).one_or_none()
    except Exception as err:
        _log.exception(err)
        user = None

    if not user:
        flask.abort(404)

    form = anitya.forms.ConfirmationForm()

    if form.validate_on_submit():
        try:
            user.admin = state
            db.session.add(user)
            db.session.commit()
            if state:
                flask.flash(f"User {user.username} is now admin")
            else:
                flask.flash(f"User {user.username} is not admin anymore")
        except Exception as err:
            _log.exception(err)
            flask.flash(str(err), "errors")
            db.session.rollback()

    return flask.redirect(flask.url_for("anitya_ui.browse_users"))


@ui_blueprint.route("/users/<user_id>/active/<state>", methods=["POST"])
@login_required
def set_user_active_state(user_id, state):
    """Set user active state"""
    if not is_admin():
        flask.abort(401)

    if state.upper() == "TRUE":
        state = True
    elif state.upper() == "FALSE":
        state = False
    else:
        flask.abort(422)

    try:
        stmt = select(models.User).filter(models.User.id == user_id)
        user = db.session.scalars(stmt).one_or_none()
    except Exception as err:
        _log.exception(err)
        user = None

    if not user:
        flask.abort(404)

    form = anitya.forms.ConfirmationForm()

    if form.validate_on_submit():
        try:
            user.active = state
            db.session.add(user)
            db.session.commit()
            if state:
                flask.flash(f"User {user.username} is no longer banned")
            else:
                flask.flash(f"User {user.username} is banned")
        except Exception as err:
            _log.exception(err)
            flask.flash(str(err), "errors")
            db.session.rollback()

    return flask.redirect(flask.url_for("anitya_ui.browse_users"))


@ui_blueprint.route("/users/<user_id>/delete", methods=["GET", "POST"])
@login_required
def delete_user(user_id):
    """Delete user"""
    if not is_admin():
        flask.abort(401)
    try:
        stmt = select(models.User).filter(models.User.id == user_id)
        user = db.session.scalars(stmt).one()
    except NoResultFound:
        flask.abort(404)

    user_name = user.username
    form = anitya.forms.ConfirmationForm()
    confirm = flask.request.form.get("confirm", False)

    if form.validate_on_submit():
        if confirm:
            db.session.delete(user)
            db.session.commit()
            flask.flash(f"User {user_name} has been removed", "success")
            return flask.redirect(flask.url_for("anitya_ui.browse_users"))

    return flask.render_template(
        "user_delete.html", current="users", user=user, form=form
    )
