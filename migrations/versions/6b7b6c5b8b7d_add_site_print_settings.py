"""add site print settings

Revision ID: 6b7b6c5b8b7d
Revises: e39546c356fa
Create Date: 2026-03-08 18:40:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '6b7b6c5b8b7d'
down_revision = 'e39546c356fa'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('sites', schema=None) as batch_op:
        batch_op.add_column(sa.Column('receipt_address', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('print_instruction', sa.String(length=255), nullable=False, server_default='แสดงต่อเจ้าหน้าที่/ลูกบ้าน'))
        batch_op.add_column(sa.Column('thank_you_message', sa.String(length=255), nullable=False, server_default='ขอบคุณที่ใช้บริการ'))
        batch_op.add_column(sa.Column('logo_image', sa.String(length=255), nullable=True))


def downgrade():
    with op.batch_alter_table('sites', schema=None) as batch_op:
        batch_op.drop_column('logo_image')
        batch_op.drop_column('thank_you_message')
        batch_op.drop_column('print_instruction')
        batch_op.drop_column('receipt_address')
