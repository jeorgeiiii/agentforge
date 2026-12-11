"""AI answers (Markdown + a JSON block) are emailed as a readable message, not raw symbols."""

import base64
import email

from agentforge_core.connector_catalog_email import build_email
from agentforge_core.readable import readable_email

ANSWER = """**NOTE:** only verified leads.

```json
{"leads": [{"company_name": "India Web Creators", "website": "https://indiawebcreators.com", "value": "High"}],
 "linkedin_posts": ["Post one", "Post two"],
 "report": "## Campaign Summary\\n- **Total verified leads:** 1\\n- Web Development: 1"}
```"""


def test_json_and_markdown_become_plain_text_and_html():
    plain, rich = readable_email(ANSWER)
    assert "{" not in plain and "**" not in plain and "```" not in plain
    assert "1. India Web Creators" in plain and "Website: https://indiawebcreators.com" in plain
    assert "Campaign Summary" in plain and "- Post one" in plain
    assert "<h2>Leads</h2>" in rich or "<h3>Leads</h3>" in rich
    assert '<a href="https://indiawebcreators.com">' in rich and "<strong>Total verified leads:</strong>" in rich


def test_plain_prose_stays_a_plain_email():
    plain, rich = readable_email("Hi Ada,\n\nThanks for the call today.\n\nBest, Bob")
    assert rich is None and plain.startswith("Hi Ada")


def test_gmail_message_has_text_and_html_parts():
    raw = build_email({"to": "a@example.com", "subject": "Report", "body": ANSWER})
    message = email.message_from_bytes(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
    assert message.get_content_type() == "multipart/alternative"
    assert [p.get_content_type() for p in message.get_payload()] == ["text/plain", "text/html"]
