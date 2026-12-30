import functools
from typing import Callable, Sequence

from app.abstract_data_product.model import AbstractDataProduct
from app.core.email.send_mail import send_mail
from app.data_products.output_ports.model import OutputPort
from app.settings import settings
from app.users.schema import User


def send_dataset_link_email(
    data_product: AbstractDataProduct,
    output_port: OutputPort,
    *,
    requester: User,
    approvers: Sequence[User],
    justification: str,
) -> Callable[[], None]:
    requester_name = f"{requester.first_name} {requester.last_name}"
    return functools.partial(
        send_mail,
        recipients=approvers,
        title=f"{requester_name} requests access to {output_port.name}",
        details={
            "Output Port": output_port.name,
            "For": data_product.name,
            "Reason": justification,
        },
        url=(
            f"{settings.HOST.rstrip('/')}/marketplace/{output_port.data_product_id}"
            f"/datasets/{output_port.id}?tab=consumers"
        ),
        reason=f"You get this email because you can approve requests for {output_port.name}.",
    )
