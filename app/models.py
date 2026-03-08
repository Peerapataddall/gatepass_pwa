from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )


class Site(TimestampMixin, db.Model):
    __tablename__ = "sites"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    code = db.Column(db.String(50), unique=True, nullable=False)
    mode = db.Column(db.String(50), nullable=False, default="residential")
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    receipt_address = db.Column(db.Text, nullable=True)
    print_instruction = db.Column(
        db.String(255),
        nullable=False,
        default="แสดงต่อเจ้าหน้าที่/ลูกบ้าน",
    )
    thank_you_message = db.Column(
        db.String(255),
        nullable=False,
        default="ขอบคุณที่ใช้บริการ",
    )
    logo_image = db.Column(db.String(255), nullable=True)

    def __repr__(self) -> str:
        return f"<Site {self.code}>"


class Destination(TimestampMixin, db.Model):
    __tablename__ = "destinations"

    id = db.Column(db.Integer, primary_key=True)
    site_id = db.Column(db.Integer, db.ForeignKey("sites.id"), nullable=False)
    type = db.Column(db.String(20), nullable=False)  # house / room
    code = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(150), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    site = db.relationship("Site", backref=db.backref("destinations", lazy=True))

    def __repr__(self) -> str:
        return f"<Destination {self.code}>"


class User(UserMixin, TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    site_id = db.Column(db.Integer, db.ForeignKey("sites.id"), nullable=True)
    destination_id = db.Column(db.Integer, db.ForeignKey("destinations.id"), nullable=True)

    role = db.Column(db.String(20), nullable=False, default="guard")  # admin / juristic / guard / resident
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    site = db.relationship("Site", backref=db.backref("users", lazy=True))
    destination = db.relationship("Destination", backref=db.backref("users", lazy=True))

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.username}>"


class VehicleEntry(TimestampMixin, db.Model):
    __tablename__ = "vehicle_entries"

    id = db.Column(db.Integer, primary_key=True)
    site_id = db.Column(db.Integer, db.ForeignKey("sites.id"), nullable=False)
    destination_id = db.Column(db.Integer, db.ForeignKey("destinations.id"), nullable=True)

    entry_no = db.Column(db.String(50), unique=True, nullable=False)
    qr_token = db.Column(db.String(120), unique=True, nullable=True)

    mode_used = db.Column(db.String(50), nullable=False, default="residential")

    plate_no = db.Column(db.String(50), nullable=False)
    vehicle_type = db.Column(db.String(50), nullable=True)
    destination_label = db.Column(db.String(150), nullable=True)

    # รูปหลักฐาน
    plate_photo = db.Column(db.String(255), nullable=True)
    idcard_photo = db.Column(db.String(255), nullable=True)

    checkin_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    checkout_at = db.Column(db.DateTime, nullable=True)

    status = db.Column(db.String(30), nullable=False, default="อยู่ภายใน")

    # การยืนยัน/สแตมป์
    resident_confirmed_at = db.Column(db.DateTime, nullable=True)
    resident_confirmed_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    stamp_status = db.Column(db.String(30), nullable=False, default="ไม่สแตมป์")
    stamped_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    stamped_at = db.Column(db.DateTime, nullable=True)

    # ค่าจอด
    parking_minutes = db.Column(db.Integer, nullable=True, default=0)
    parking_fee = db.Column(db.Numeric(10, 2), nullable=True, default=0)
    discount_amount = db.Column(db.Numeric(10, 2), nullable=True, default=0)
    final_fee = db.Column(db.Numeric(10, 2), nullable=True, default=0)

    note = db.Column(db.Text, nullable=True)

    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    updated_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    site = db.relationship("Site", backref=db.backref("vehicle_entries", lazy=True))
    destination = db.relationship("Destination", backref=db.backref("vehicle_entries", lazy=True))

    def __repr__(self) -> str:
        return f"<VehicleEntry {self.entry_no} {self.plate_no}>"


class ParkingRule(TimestampMixin, db.Model):
    __tablename__ = "parking_rules"

    id = db.Column(db.Integer, primary_key=True)
    site_id = db.Column(db.Integer, db.ForeignKey("sites.id"), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    free_minutes = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    site = db.relationship("Site", backref=db.backref("parking_rules", lazy=True))

    def __repr__(self) -> str:
        return f"<ParkingRule {self.name}>"


class ParkingRuleStep(TimestampMixin, db.Model):
    __tablename__ = "parking_rule_steps"

    id = db.Column(db.Integer, primary_key=True)
    parking_rule_id = db.Column(db.Integer, db.ForeignKey("parking_rules.id"), nullable=False)
    start_minute = db.Column(db.Integer, nullable=False)
    end_minute = db.Column(db.Integer, nullable=True)
    fee = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    sort_order = db.Column(db.Integer, nullable=False, default=1)

    parking_rule = db.relationship(
        "ParkingRule",
        backref=db.backref(
            "steps",
            lazy=True,
            order_by="ParkingRuleStep.sort_order.asc()",
        ),
    )

    def __repr__(self) -> str:
        return f"<ParkingRuleStep {self.start_minute}-{self.end_minute}>"
