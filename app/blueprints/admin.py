import os
from datetime import datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import ParkingRule, ParkingRuleStep, Site, VehicleEntry

bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_only():
    if not current_user.is_authenticated:
        return redirect(url_for("auth.login"))
    if current_user.role not in ["admin", "juristic"]:
        flash("หน้านี้สำหรับผู้ดูแลระบบเท่านั้น", "warning")
        return redirect(url_for("home"))
    return None


def save_site_logo(file_storage) -> str | None:
    if not file_storage or not file_storage.filename:
        return None

    original_name = secure_filename(file_storage.filename)
    ext = os.path.splitext(original_name)[1].lower() or ".png"
    filename = f"site_logo_{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}{ext}"

    upload_dir = os.path.join(current_app.root_path, "static", "uploads", "site")
    os.makedirs(upload_dir, exist_ok=True)

    file_path = os.path.join(upload_dir, filename)
    file_storage.save(file_path)
    return filename


def _get_current_site() -> Site | None:
    if current_user.site_id:
        return Site.query.get(current_user.site_id)
    return Site.query.first()


def _get_or_create_parking_rule(site_id: int) -> ParkingRule:
    rule = ParkingRule.query.filter_by(site_id=site_id, is_active=True).first()
    if rule:
        return rule

    rule = ParkingRule(
        site_id=site_id,
        name="กฎค่าจอดหลัก",
        free_minutes=0,
        is_active=True,
    )
    db.session.add(rule)
    db.session.flush()

    default_steps = [
        {"start_minute": 0, "end_minute": 120, "fee": Decimal("0.00"), "sort_order": 1},
        {"start_minute": 121, "end_minute": 180, "fee": Decimal("40.00"), "sort_order": 2},
        {"start_minute": 181, "end_minute": 240, "fee": Decimal("60.00"), "sort_order": 3},
    ]

    for row in default_steps:
        step = ParkingRuleStep(
            parking_rule_id=rule.id,
            start_minute=row["start_minute"],
            end_minute=row["end_minute"],
            fee=row["fee"],
            sort_order=row["sort_order"],
        )
        db.session.add(step)

    db.session.commit()
    return rule


def _safe_int(value, default=None):
    try:
        if value is None or str(value).strip() == "":
            return default
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _safe_decimal(value, default=None):
    try:
        if value is None or str(value).strip() == "":
            return default
        return Decimal(str(value).strip())
    except (InvalidOperation, TypeError, ValueError):
        return default


def _validate_parking_steps(rows: list[dict]) -> list[str]:
    errors: list[str] = []

    if not rows:
        errors.append("กรุณาเพิ่มช่วงเวลาค่าจอดอย่างน้อย 1 ช่วง")
        return errors

    rows_sorted = sorted(rows, key=lambda x: x["sort_order"])

    for idx, row in enumerate(rows_sorted, start=1):
        start_minute = row["start_minute"]
        end_minute = row["end_minute"]
        fee = row["fee"]

        if start_minute is None:
            errors.append(f"แถวที่ {idx}: กรุณากรอกนาทีเริ่มต้น")
            continue

        if end_minute is not None and end_minute < start_minute:
            errors.append(f"แถวที่ {idx}: นาทีสิ้นสุดต้องไม่น้อยกว่านาทีเริ่มต้น")

        if fee is None:
            errors.append(f"แถวที่ {idx}: กรุณากรอกค่าจอด")
            continue

        if fee < 0:
            errors.append(f"แถวที่ {idx}: ค่าจอดต้องไม่ติดลบ")

    if errors:
        return errors

    for i in range(len(rows_sorted) - 1):
        current_row = rows_sorted[i]
        next_row = rows_sorted[i + 1]

        current_end = current_row["end_minute"]
        next_start = next_row["start_minute"]

        if current_end is None:
            errors.append(f"แถวที่ {i+1}: แถวที่ไม่มีนาทีสิ้นสุดต้องเป็นแถวสุดท้ายเท่านั้น")
            break

        if next_start != current_end + 1:
            errors.append(
                f"ช่วงเวลาไม่ต่อเนื่องระหว่างแถวที่ {i+1} และ {i+2} "
                f"(ควรเริ่มที่ {current_end + 1})"
            )

    return errors


@bp.route("/")
@login_required
def dashboard():
    guard = admin_only()
    if guard:
        return guard

    active_count = VehicleEntry.query.filter_by(status="อยู่ภายใน").count()
    stamped_count = VehicleEntry.query.filter_by(status="อยู่ภายใน", stamp_status="สแตมป์แล้ว").count()
    site = _get_current_site()

    return render_template(
        "admin/dashboard.html",
        page_title="หน้าผู้ดูแลระบบ",
        active_count=active_count,
        stamped_count=stamped_count,
        site=site,
    )


@bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    guard = admin_only()
    if guard:
        return guard

    site = _get_current_site()
    if not site:
        flash("ไม่พบข้อมูลโครงการ", "danger")
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        site.name = request.form.get("name", "").strip() or site.name
        site.receipt_address = request.form.get("receipt_address", "").strip() or None
        site.print_instruction = (
            request.form.get("print_instruction", "").strip() or "แสดงต่อเจ้าหน้าที่/ลูกบ้าน"
        )
        site.thank_you_message = (
            request.form.get("thank_you_message", "").strip() or "ขอบคุณที่ใช้บริการ"
        )

        logo_file = request.files.get("logo_image")
        if logo_file and logo_file.filename:
            site.logo_image = save_site_logo(logo_file)

        db.session.commit()
        flash("บันทึกข้อมูลสำหรับ QR Print เรียบร้อย", "success")
        return redirect(url_for("admin.settings"))

    return render_template(
        "admin/settings.html",
        page_title="ตั้งค่าระบบพิมพ์ QR",
        site=site,
    )


@bp.route("/parking-rules", methods=["GET", "POST"])
@login_required
def parking_rules():
    guard = admin_only()
    if guard:
        return guard

    site = _get_current_site()
    if not site:
        flash("ไม่พบข้อมูลโครงการ", "danger")
        return redirect(url_for("admin.dashboard"))

    rule = _get_or_create_parking_rule(site.id)

    if request.method == "POST":
        rule_name = request.form.get("rule_name", "").strip() or "กฎค่าจอดหลัก"

        start_minutes = request.form.getlist("start_minute[]")
        end_minutes = request.form.getlist("end_minute[]")
        fees = request.form.getlist("fee[]")

        max_len = max(len(start_minutes), len(end_minutes), len(fees), 0)
        rows: list[dict] = []

        for i in range(max_len):
            start_raw = start_minutes[i] if i < len(start_minutes) else ""
            end_raw = end_minutes[i] if i < len(end_minutes) else ""
            fee_raw = fees[i] if i < len(fees) else ""

            if not str(start_raw).strip() and not str(end_raw).strip() and not str(fee_raw).strip():
                continue

            rows.append(
                {
                    "start_minute": _safe_int(start_raw),
                    "end_minute": _safe_int(end_raw),
                    "fee": _safe_decimal(fee_raw),
                    "sort_order": len(rows) + 1,
                }
            )

        errors = _validate_parking_steps(rows)

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "admin/parking_rules.html",
                page_title="ตั้งค่าค่าจอด",
                site=site,
                rule=rule,
                form_rows=rows,
            )

        rule.name = rule_name
        rule.is_active = True

        ParkingRuleStep.query.filter_by(parking_rule_id=rule.id).delete()

        for row in rows:
            step = ParkingRuleStep(
                parking_rule_id=rule.id,
                start_minute=row["start_minute"],
                end_minute=row["end_minute"],
                fee=row["fee"],
                sort_order=row["sort_order"],
            )
            db.session.add(step)

        db.session.commit()
        flash("บันทึกกฎค่าจอดเรียบร้อย", "success")
        return redirect(url_for("admin.parking_rules"))

    steps = sorted(rule.steps, key=lambda x: x.sort_order)
    return render_template(
        "admin/parking_rules.html",
        page_title="ตั้งค่าค่าจอด",
        site=site,
        rule=rule,
        steps=steps,
        form_rows=None,
    )


@bp.route("/active")
@login_required
def active_entries():
    guard = admin_only()
    if guard:
        return guard

    rows = (
        VehicleEntry.query.filter_by(status="อยู่ภายใน")
        .order_by(VehicleEntry.checkin_at.desc())
        .all()
    )
    return render_template(
        "admin/active_entries.html",
        page_title="รถที่อยู่ภายใน (หลังบ้าน)",
        rows=rows,
    )


@bp.route("/stamp/<int:entry_id>", methods=["POST"])
@login_required
def stamp_entry(entry_id: int):
    guard = admin_only()
    if guard:
        return guard

    entry = VehicleEntry.query.get_or_404(entry_id)

    if entry.status != "อยู่ภายใน":
        flash("ไม่สามารถสแตมป์รายการที่ออกแล้วได้", "warning")
        return redirect(url_for("admin.active_entries"))

    entry.stamp_status = "สแตมป์แล้ว"
    entry.stamped_by_user_id = current_user.id
    entry.updated_by = current_user.id
    entry.stamped_at = datetime.utcnow()

    db.session.commit()

    flash(f"สแตมป์รายการ {entry.entry_no} เรียบร้อย", "success")
    return redirect(url_for("admin.active_entries"))


@bp.route("/unstamp/<int:entry_id>", methods=["POST"])
@login_required
def unstamp_entry(entry_id: int):
    guard = admin_only()
    if guard:
        return guard

    entry = VehicleEntry.query.get_or_404(entry_id)

    if entry.status != "อยู่ภายใน":
        flash("ไม่สามารถยกเลิกสแตมป์รายการที่ออกแล้วได้", "warning")
        return redirect(url_for("admin.active_entries"))

    entry.stamp_status = "ไม่สแตมป์"
    entry.stamped_by_user_id = None
    entry.stamped_at = None
    entry.updated_by = current_user.id

    db.session.commit()

    flash(f"ยกเลิกสแตมป์รายการ {entry.entry_no} เรียบร้อย", "info")
    return redirect(url_for("admin.active_entries"))