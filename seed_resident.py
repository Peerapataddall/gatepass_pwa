from app import create_app
from app.extensions import db
from app.models import Site, Destination, User

app = create_app()

with app.app_context():
    site = Site.query.filter_by(code="MAIN").first()
    if not site:
        print("ไม่พบ Site MAIN")
        raise SystemExit(1)

    destination = Destination.query.filter_by(site_id=site.id, code="99/3").first()
    if not destination:
        print("ไม่พบบ้าน/ห้อง 99/3")
        raise SystemExit(1)

    user = User.query.filter_by(username="resident1").first()
    if not user:
        user = User(
            site_id=site.id,
            destination_id=destination.id,
            role="resident",
            username="resident1",
            full_name="ลูกบ้าน 99/3",
            is_active=True,
        )
        user.set_password("1234")
        db.session.add(user)
        db.session.commit()
        print("สร้าง resident สำเร็จ | username=resident1 | password=1234")
    else:
        print("มี resident1 อยู่แล้ว")