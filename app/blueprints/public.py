from datetime import datetime, UTC

from flask import Blueprint, render_template, request

from app.models import VehicleEntry
from app.utils.parking import calculate_parking_fee
from app.utils.qr import make_qr_data_uri

bp = Blueprint("public", __name__)


@bp.route("/pass/<token>")
def visitor_pass(token):
    entry = VehicleEntry.query.filter_by(qr_token=token).first_or_404()

    if entry.status == "อยู่ภายใน":
        parked_minutes = int(
            (datetime.now(UTC).replace(tzinfo=None) - entry.checkin_at).total_seconds() // 60
        )
        if parked_minutes < 0:
            parked_minutes = 0

        current_fee = calculate_parking_fee(entry.site_id, parked_minutes)
        if entry.stamp_status == "สแตมป์แล้ว":
            current_fee = 0
    else:
        parked_minutes = entry.parking_minutes or 0
        current_fee = entry.final_fee or 0

    pass_url = request.url
    qr_data_uri = make_qr_data_uri(pass_url)

    return render_template(
        "public/pass.html",
        page_title="QR Visitor Pass",
        entry=entry,
        parked_minutes=parked_minutes,
        current_fee=current_fee,
        pass_url=pass_url,
        qr_data_uri=qr_data_uri,
    )