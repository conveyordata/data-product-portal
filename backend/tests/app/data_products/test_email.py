from unittest.mock import patch

from app.data_products.email import send_dataset_link_email
from app.settings import settings
from tests.factories import DataProductFactory, OutputPortFactory, UserFactory


@patch("app.core.email.send_mail.smtplib.SMTP")
def test_send_dataset_link_email__shows_the_request_and_links_to_it(smtp, session):
    output_port = OutputPortFactory(name="Logged hours")
    approver = UserFactory()

    send_dataset_link_email(
        DataProductFactory(name="Budget <b>Check</b>"),
        output_port,
        requester=UserFactory(first_name="Julie", last_name="Janssens"),
        approvers=[approver],
        justification="Compare hours & grants",
    )()

    message = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
    text = message.get_body(("plain",)).get_content()
    html = message.get_body(("html",)).get_content()
    url = (
        f"{settings.HOST.rstrip('/')}/marketplace/{output_port.data_product_id}"
        f"/datasets/{output_port.id}?tab=consumers"
    )
    assert message["To"] == approver.email
    assert message["Subject"] == "Julie Janssens requests access to Logged hours"
    assert "Compare hours & grants" in text
    assert url in text
    assert f'href="{url}"' in html
    assert "Budget &lt;b&gt;Check&lt;/b&gt;" in html
