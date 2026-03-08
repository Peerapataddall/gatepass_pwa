from decimal import Decimal

from app.models import ParkingRule


def calculate_parking_fee(site_id: int, parked_minutes: int) -> Decimal:
    """
    คำนวณค่าจอดแบบสะสม (Cumulative Tier)

    ตัวอย่าง rule
    0-120 นาที = 0
    121-180 นาที = 40
    181-240 นาที = 60

    ถ้าจอด 225 นาที
    → 40 + 60 = 100
    """

    rule = ParkingRule.query.filter_by(site_id=site_id, is_active=True).first()

    if not rule:
        return Decimal("0.00")

    steps = sorted(rule.steps, key=lambda x: x.sort_order)

    if not steps:
        return Decimal("0.00")

    total_fee = Decimal("0.00")

    for step in steps:
        start = step.start_minute
        end = step.end_minute
        fee = Decimal(step.fee)

        # step แบบไม่มี end (ขั้นสุดท้าย)
        if end is None:
            if parked_minutes >= start:
                total_fee += fee
            continue

        # ถ้าเวลาจอดมากกว่าหรือเท่ากับช่วงนี้
        if parked_minutes >= start:
            total_fee += fee

    return total_fee