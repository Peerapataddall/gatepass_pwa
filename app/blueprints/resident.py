from datetime import datetime

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user

from app.extensions import db
from app.models import VehicleEntry

bp = Blueprint("resident", __name__, url_prefix="/resident")


def resident_only():
    if not current_user.is_authenticated:
        return redirect(url_for("auth.login"))
    if current_user.role != "resident":
        flash("หน้านี้สำหรับลูกบ้านเท่านั้น", "warning")
        return redirect(url_for("home"))
    if not current_user.destination_id:
        flash("บัญชีลูกบ้านนี้ยังไม่ได้ผูกกับบ้าน/ห้อง", "warning")
        return redirect(url_for("home"))
    return None


@bp.route("/")
@login_required
def dashboard():
    guard = resident_only()
    if guard:
        return guard

    active_rows = (
        VehicleEntry.query.filter_by(
            status="อยู่ภายใน",
            destination_id=current_user.destination_id,
        )
        .order_by(VehicleEntry.checkin_at.desc())
        .all()
    )

    recent_rows = (
        VehicleEntry.query.filter_by(destination_id=current_user.destination_id)
        .order_by(VehicleEntry.checkin_at.desc())
        .limit(10)
        .all()
    )

    return render_template(
        "resident/dashboard.html",
        page_title="หน้าลูกบ้าน",
        active_rows=active_rows,
        recent_rows=recent_rows,
    )


@bp.route("/scan")
@login_required
def scan_page():
    guard = resident_only()
    if guard:
        return guard

    return render_template(
        "resident/scan.html",
        page_title="สแกน QR เพื่อสแตมป์",
    )


@bp.route("/scan/<token>", methods=["GET", "POST"])
@login_required
def scan_token(token: str):
    guard = resident_only()
    if guard:
        return guard

    entry = VehicleEntry.query.filter_by(qr_token=token).first_or_404()

    if entry.destination_id != current_user.destination_id:
        flash("QR นี้ไม่ได้ผูกกับบ้าน/ห้องของคุณ", "danger")
        return redirect(url_for("resident.dashboard"))

    if request.method == "POST":
        if entry.status != "อยู่ภายใน":
            flash("ไม่สามารถสแตมป์รายการที่ออกแล้วได้", "warning")
            return redirect(url_for("resident.dashboard"))

        entry.stamp_status = "สแตมป์แล้ว"
        entry.stamped_by_user_id = current_user.id
        entry.stamped_at = datetime.utcnow()
        entry.updated_by = current_user.id
        db.session.commit()
        flash(f"สแกนและสแตมป์รายการ {entry.entry_no} เรียบร้อย", "success")
        return redirect(url_for("resident.dashboard"))

    return render_template(
        "resident/scan_result.html",
        page_title="ตรวจสอบ QR สำหรับลูกบ้าน",
        entry=entry,
    )


@bp.route("/stamp/<int:entry_id>", methods=["POST"])
@login_required
def stamp_entry(entry_id: int):
    guard = resident_only()
    if guard:
        return guard

    entry = VehicleEntry.query.get_or_404(entry_id)

    if entry.destination_id != current_user.destination_id:
        flash("คุณไม่มีสิทธิ์จัดการรายการนี้", "danger")
        return redirect(url_for("resident.dashboard"))

    if entry.status != "อยู่ภายใน":
        flash("ไม่สามารถสแตมป์รายการที่ออกแล้วได้", "warning")
        return redirect(url_for("resident.dashboard"))

    entry.stamp_status = "สแตมป์แล้ว"
    entry.stamped_by_user_id = current_user.id
    entry.stamped_at = datetime.utcnow()
    entry.updated_by = current_user.id

    db.session.commit()

    flash(f"สแตมป์รายการ {entry.entry_no} เรียบร้อย", "success")
    return redirect(url_for("resident.dashboard"))


@bp.route("/unstamp/<int:entry_id>", methods=["POST"])
@login_required
def unstamp_entry(entry_id: int):
    guard = resident_only()
    if guard:
        return guard

    entry = VehicleEntry.query.get_or_404(entry_id)

    if entry.destination_id != current_user.destination_id:
        flash("คุณไม่มีสิทธิ์จัดการรายการนี้", "danger")
        return redirect(url_for("resident.dashboard"))

    if entry.status != "อยู่ภายใน":
        flash("ไม่สามารถยกเลิกสแตมป์รายการที่ออกแล้วได้", "warning")
        return redirect(url_for("resident.dashboard"))

    entry.stamp_status = "ไม่สแตมป์"
    entry.stamped_by_user_id = None
    entry.stamped_at = None
    entry.updated_by = current_user.id

    db.session.commit()

    flash(f"ยกเลิกสแตมป์รายการ {entry.entry_no} เรียบร้อย", "info")
    return redirect(url_for("resident.dashboard"))
