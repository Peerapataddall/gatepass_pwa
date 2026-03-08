from app import create_app
from app.extensions import db
from app.models import Site, User

app = create_app()

with app.app_context():
    site = Site.query.filter_by(code="MAIN").first()
    if not site:
        site = Site(name="โครงการหลัก", code="MAIN", mode="residential", is_active=True)
        db.session.add(site)
        db.session.commit()

    user = User.query.filter_by(username="admin").first()
    if not user:
        user = User(
            site_id=site.id,
            role="admin",
            username="admin",
            full_name="ผู้ดูแลระบบ",
            is_active=True,
        )
        user.set_password("1234")
        db.session.add(user)
        db.session.commit()
        print("สร้าง admin สำเร็จ | username=admin | password=1234")
    else:
        print("มี admin อยู่แล้ว")