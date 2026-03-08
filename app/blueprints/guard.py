import os
import secrets
from datetime import date, datetime, UTC
from decimal import Decimal
from urllib.parse import urlparse

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import Destination, ParkingRule, Site, VehicleEntry
from app.utils.parking import calculate_parking_fee
from app.utils.qr import make_qr_data_uri

bp = Blueprint("guard", __name__, url_prefix="/guard")


def generate_entry_no() -> str:
    now = datetime.now()
    prefix = now.strftime("EN%y%m%d")
    count_today = VehicleEntry.query.filter(
        VehicleEntry.entry_no.like(f"{prefix}%")
    ).count() + 1
    return f"{prefix}{count_today:04d}"


def generate_qr_token() -> str:
    while True:
        token = secrets.token_urlsafe(16)
        exists = VehicleEntry.query.filter_by(qr_token=token).first()
        if not exists:
            return token


def save_uploaded_file(file_storage, prefix: str) -> str | None:
    if not file_storage or not file_storage.filename:
        return None

    original_name = secure_filename(file_storage.filename)
    ext = os.path.splitext(original_name)[1].lower() or ".jpg"
    filename = f"{prefix}_{datetime.now().strftime('%Y%m%d%H%M%S%f')}{ext}"

    upload_dir = os.path.join(current_app.root_path, "static", "uploads", "vehicles")
    os.makedirs(upload_dir, exist_ok=True)

    file_path = os.path.join(upload_dir, filename)
    file_storage.save(file_path)

    return filename


def get_site_for_current_user() -> Site | None:
    if current_user.is_authenticated and current_user.site_id:
        return Site.query.get(current_user.site_id)
    return Site.query.first()


def extract_token_from_scan(raw_value: str) -> str:
    value = (raw_value or "").strip()
    if not value:
        return ""

    if "/pass/" in value:
        return value.rsplit("/pass/", 1)[-1].split("?", 1)[0].strip("/")

    if "/resident/scan/" in value:
        return value.rsplit("/resident/scan/", 1)[-1].split("?", 1)[0].strip("/")

    if "/guard/scan/resolve/" in value:
        return value.rsplit("/guard/scan/resolve/", 1)[-1].split("?", 1)[0].strip("/")

    parsed = urlparse(value)
    if parsed.scheme and parsed.netloc and parsed.path:
        return parsed.path.rstrip("/").split("/")[-1]

    return value


def get_active_parking_rule(site_id: int) -> ParkingRule | None:
    return ParkingRule.query.filter_by(site_id=site_id, is_active=True).first()


def build_parking_breakdown(site_id: int, parked_minutes: int) -> list[dict]:
    """
    สร้าง breakdown ค่าจอดแบบสะสมรายช่วง

    ตัวอย่าง rule
    0-120 นาที = 0
    121-180 นาที = 40
    181-240 นาที = 60

    parked_minutes = 225
    ผลลัพธ์:
    [
      {"label": "0 - 120 นาที", "fee": 0, "applied": True},
      {"label": "121 - 180 นาที", "fee": 40, "applied": True},
      {"label": "181 - 240 นาที", "fee": 60, "applied": True},
    ]
    """

    rule = get_active_parking_rule(site_id)
    if not rule:
        return []

    steps = sorted(rule.steps, key=lambda x: x.sort_order)
    breakdown: list[dict] = []

    for step in steps:
        start = step.start_minute
        end = step.end_minute
        fee = Decimal(step.fee)

        if end is None:
            label = f"{start} นาทีขึ้นไป"
            applied = parked_minutes >= start
        else:
            label = f"{start} - {end} นาที"
            applied = parked_minutes >= start

        breakdown.append(
            {
                "start_minute": start,
                "end_minute": end,
                "fee": fee,
                "label": label,
                "applied": applied,
            }
        )

    return breakdown


@bp.route("/")
@login_required
def dashboard():
    today = date.today()

    inside_count = VehicleEntry.query.filter_by(status="อยู่ภายใน").count()

    today_in = (
        db.session.query(func.count(VehicleEntry.id))
        .filter(func.date(VehicleEntry.checkin_at) == today)
        .scalar()
    ) or 0

    today_out = (
        db.session.query(func.count(VehicleEntry.id))
        .filter(
            VehicleEntry.status == "ออกแล้ว",
            func.date(VehicleEntry.checkout_at) == today,
        )
        .scalar()
    ) or 0

    today_income = (
        db.session.query(func.sum(VehicleEntry.final_fee))
        .filter(
            VehicleEntry.status == "ออกแล้ว",
            func.date(VehicleEntry.checkout_at) == today,
        )
        .scalar()
    ) or 0

    return render_template(
        "guard/dashboard.html",
        page_title="หน้ารปภ.",
        inside_count=inside_count,
        today_in=today_in,
        today_out=today_out,
        today_income=today_income,
    )


@bp.route("/checkin", methods=["GET", "POST"])
@login_required
def checkin():
    destinations = (
        Destination.query.filter_by(is_active=True)
        .order_by(Destination.code.asc())
        .all()
    )

    if request.method == "POST":
        plate_no = request.form.get("plate_no", "").strip()
        vehicle_type = request.form.get("vehicle_type", "").strip()
        destination_id = request.form.get("destination_id", type=int)
        note = request.form.get("note", "").strip()

        plate_file = request.files.get("plate_photo")
        idcard_file = request.files.get("idcard_photo")

        if not plate_no:
            flash("กรุณากรอกเลขทะเบียนรถ", "danger")
            return render_template(
                "guard/checkin.html",
                page_title="บันทึกรถเข้า",
                destinations=destinations,
            )

        destination = Destination.query.get(destination_id) if destination_id else None

        entry_no = generate_entry_no()
        qr_token = generate_qr_token()

        plate_filename = save_uploaded_file(plate_file, f"{entry_no}_plate")
        idcard_filename = save_uploaded_file(idcard_file, f"{entry_no}_idcard")

        entry = VehicleEntry(
            site_id=current_user.site_id or 1,
            destination_id=destination.id if destination else None,
            entry_no=entry_no,
            qr_token=qr_token,
            mode_used="residential",
            plate_no=plate_no,
            vehicle_type=vehicle_type or None,
            destination_label=destination.code if destination else None,
            status="อยู่ภายใน",
            note=note or None,
            plate_photo=plate_filename,
            idcard_photo=idcard_filename,
            created_by=current_user.id,
            updated_by=current_user.id,
        )

        db.session.add(entry)
        db.session.commit()

        return redirect(url_for("guard.qr_pass", entry_id=entry.id))

    return render_template(
        "guard/checkin.html",
        page_title="บันทึกรถเข้า",
        destinations=destinations,
    )


@bp.route("/entry/<int:entry_id>")
@login_required
def entry_detail(entry_id: int):
    entry = VehicleEntry.query.get_or_404(entry_id)

    current_minutes = int((datetime.now(UTC).replace(tzinfo=None) - entry.checkin_at).total_seconds() // 60)
    if current_minutes < 0:
        current_minutes = 0

    parking_breakdown = build_parking_breakdown(entry.site_id, current_minutes)
    current_fee = calculate_parking_fee(entry.site_id, current_minutes)
    stamped_override = entry.stamp_status == "สแตมป์แล้ว"

    if stamped_override:
        current_fee = Decimal("0.00")

    return render_template(
        "guard/entry_detail.html",
        page_title=f"รายละเอียดรถเข้า {entry.entry_no}",
        entry=entry,
        current_minutes=current_minutes,
        current_fee=current_fee,
        parking_breakdown=parking_breakdown,
        stamped_override=stamped_override,
    )


@bp.route("/qr-pass/<int:entry_id>")
@login_required
def qr_pass(entry_id: int):
    entry = VehicleEntry.query.get_or_404(entry_id)

    if not entry.qr_token:
        entry.qr_token = generate_qr_token()
        db.session.commit()

    pass_url = url_for("public.visitor_pass", token=entry.qr_token, _external=True)
    resident_stamp_url = url_for("resident.scan_token", token=entry.qr_token, _external=True)
    qr_print_url = url_for("guard.qr_print", entry_id=entry.id)
    qr_data_uri = make_qr_data_uri(resident_stamp_url)

    return render_template(
        "guard/qr_pass.html",
        page_title="QR Pass",
        entry=entry,
        pass_url=pass_url,
        resident_stamp_url=resident_stamp_url,
        qr_print_url=qr_print_url,
        qr_data_uri=qr_data_uri,
    )


@bp.route("/qr-print/<int:entry_id>")
@login_required
def qr_print(entry_id: int):
    entry = VehicleEntry.query.get_or_404(entry_id)

    if not entry.qr_token:
        entry.qr_token = generate_qr_token()
        db.session.commit()

    site = get_site_for_current_user() or entry.site
    resident_stamp_url = url_for("resident.scan_token", token=entry.qr_token, _external=True)
    qr_data_uri = make_qr_data_uri(resident_stamp_url)

    return render_template(
        "guard/qr_print.html",
        page_title="พิมพ์ QR Pass",
        entry=entry,
        site=site,
        qr_data_uri=qr_data_uri,
        resident_stamp_url=resident_stamp_url,
    )


@bp.route("/scan", methods=["GET", "POST"])
@login_required
def scan_qr():
    if request.method == "POST":
        token = extract_token_from_scan(request.form.get("raw_value", ""))
        if not token:
            flash("ไม่พบข้อมูล QR ที่สแกนได้", "warning")
            return redirect(url_for("guard.scan_qr"))
        return redirect(url_for("guard.resolve_scan", token=token))

    return render_template(
        "guard/scan_qr.html",
        page_title="สแกน QR สำหรับรปภ.",
    )


@bp.route("/scan/resolve/<token>")
@login_required
def resolve_scan(token: str):
    entry = VehicleEntry.query.filter_by(qr_token=token).first()
    if not entry:
        flash("ไม่พบรายการจาก QR นี้", "danger")
        return redirect(url_for("guard.scan_qr"))
    return redirect(url_for("guard.entry_detail", entry_id=entry.id))


@bp.route("/active")
@login_required
def active_list():
    q = request.args.get("q", "").strip()

    query = VehicleEntry.query.filter_by(status="อยู่ภายใน")

    if q:
        query = query.filter(VehicleEntry.plate_no.contains(q))

    rows = query.order_by(VehicleEntry.checkin_at.desc()).all()

    return render_template(
        "guard/active_list.html",
        page_title="รถที่อยู่ภายใน",
        rows=rows,
        q=q,
    )


@bp.route("/checkout/<int:entry_id>", methods=["GET", "POST"])
@login_required
def checkout(entry_id: int):
    entry = VehicleEntry.query.get_or_404(entry_id)

    if entry.status != "อยู่ภายใน":
        flash("รายการนี้ไม่ได้อยู่ในสถานะรถที่อยู่ภายใน", "warning")
        return redirect(url_for("guard.active_list"))

    if request.method == "POST":
        checkout_note = request.form.get("checkout_note", "").strip()

        checkout_time = datetime.now(UTC).replace(tzinfo=None)
        parked_minutes = int((checkout_time - entry.checkin_at).total_seconds() // 60)
        if parked_minutes < 0:
            parked_minutes = 0

        parking_breakdown = build_parking_breakdown(entry.site_id, parked_minutes)
        parking_fee = calculate_parking_fee(entry.site_id, parked_minutes)

        final_fee = parking_fee
        if entry.stamp_status == "สแตมป์แล้ว":
            final_fee = Decimal("0.00")

        entry.checkout_at = checkout_time
        entry.parking_minutes = parked_minutes
        entry.parking_fee = parking_fee
        entry.final_fee = final_fee
        entry.status = "ออกแล้ว"
        if checkout_note:
            entry.note = f"{entry.note or ''}\n[CHECKOUT] {checkout_note}".strip()
        entry.updated_by = current_user.id

        db.session.commit()
        flash(f"บันทึกการรถออกเรียบร้อย ({entry.entry_no})", "success")
        return redirect(url_for("guard.history"))

    parked_minutes = int((datetime.now(UTC).replace(tzinfo=None) - entry.checkin_at).total_seconds() // 60)
    if parked_minutes < 0:
        parked_minutes = 0

    parking_breakdown = build_parking_breakdown(entry.site_id, parked_minutes)
    parking_fee = calculate_parking_fee(entry.site_id, parked_minutes)
    stamped_override = entry.stamp_status == "สแตมป์แล้ว"
    final_fee = Decimal("0.00") if stamped_override else parking_fee

    return render_template(
        "guard/checkout.html",
        page_title="รถออก / ชำระค่าจอด",
        entry=entry,
        parked_minutes=parked_minutes,
        parking_fee=parking_fee,
        final_fee=final_fee,
        parking_breakdown=parking_breakdown,
        stamped_override=stamped_override,
    )


@bp.route("/history")
@login_required
def history():
    q = request.args.get("q", "").strip()

    query = VehicleEntry.query.filter_by(status="ออกแล้ว")
    if q:
        query = query.filter(VehicleEntry.plate_no.contains(q))

    rows = query.order_by(VehicleEntry.checkout_at.desc(), VehicleEntry.checkin_at.desc()).all()

    return render_template(
        "guard/history.html",
        page_title="ประวัติรถเข้า-ออก",
        rows=rows,
        q=q,
    )