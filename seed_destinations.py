from app import create_app
from app.extensions import db
from app.models import Site, Destination

app = create_app()

with app.app_context():
    site = Site.query.filter_by(code="MAIN").first()
    if not site:
        site = Site(name="โครงการหลัก", code="MAIN", mode="residential", is_active=True)
        db.session.add(site)
        db.session.commit()

    sample_destinations = [
        ("house", "99/1", "บ้าน 99/1"),
        ("house", "99/2", "บ้าน 99/2"),
        ("house", "99/3", "บ้าน 99/3"),
        ("room", "A-101", "ห้อง A-101"),
        ("room", "A-102", "ห้อง A-102"),
    ]

    for dtype, code, name in sample_destinations:
        exists = Destination.query.filter_by(site_id=site.id, code=code).first()
        if not exists:
            db.session.add(
                Destination(
                    site_id=site.id,
                    type=dtype,
                    code=code,
                    name=name,
                    is_active=True,
                )
            )

    db.session.commit()
    print("เพิ่มบ้าน/ห้องตัวอย่างเรียบร้อย")