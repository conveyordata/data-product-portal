from typing import Sequence

from app.core.email.send_mail import send_mail
from app.data_products.schema import DataProduct
from app.settings import settings
from app.users.schema import User


def send_role_assignment_request_email(
    identity_display_name: str,
    role_assignment_data_product: DataProduct,
    approvers: Sequence[User],
) -> None:
    name = role_assignment_data_product.name
    send_mail(
        approvers,
        title=f"{identity_display_name} wants to join {name}",
        details={"Data Product": name, "Requested for": identity_display_name},
        url=(
            f"{settings.HOST.rstrip('/')}/studio/"
            f"{role_assignment_data_product.id}?tab=team"
        ),
        reason=f"You get this email because you can approve requests for {name}.",
    )
