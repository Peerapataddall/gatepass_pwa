import secrets

from app import create_app
from app.extensions import db
from app.models import VehicleEntry

app = create_app()


def generate_token():
    while True:
        token = secrets.token_urlsafe(16)
        exists = VehicleEntry.query.filter_by(qr_token=token).first()
        if not exists:
            return token


with app.app_context():
    rows = VehicleEntry.query.filter(
        (VehicleEntry.qr_token.is_(None)) | (VehicleEntry.qr_token == "")
    ).all()

    for row in rows:
        row.qr_token = generate_token()

    db.session.commit()
    print(f"อัปเดต qr_token เรียบร้อย {len(rows)} รายการ")