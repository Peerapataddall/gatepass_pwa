from app import create_app
from app.extensions import db
from app.models import Site, ParkingRule, ParkingRuleStep

app = create_app()

with app.app_context():
    site = Site.query.filter_by(code="MAIN").first()
    if not site:
        print("ไม่พบ Site MAIN")
        raise SystemExit(1)

    rule = ParkingRule.query.filter_by(site_id=site.id, name="เรทราคาหลัก").first()
    if not rule:
        rule = ParkingRule(
            site_id=site.id,
            name="เรทราคาหลัก",
            free_minutes=15,
            is_active=True,
        )
        db.session.add(rule)
        db.session.commit()

    existing_steps = ParkingRuleStep.query.filter_by(parking_rule_id=rule.id).count()
    if existing_steps == 0:
        steps = [
            (1, 1, 45, 20),
            (2, 46, 120, 40),
            (3, 121, 180, 60),
            (4, 181, None, 100),
        ]

        for sort_order, start_minute, end_minute, fee in steps:
            db.session.add(
                ParkingRuleStep(
                    parking_rule_id=rule.id,
                    start_minute=start_minute,
                    end_minute=end_minute,
                    fee=fee,
                    sort_order=sort_order,
                )
            )

        db.session.commit()

    print("เพิ่มเรทราคาจอดเรียบร้อย")