"""Billing kill switch: turns off billing for the Pulse project once a budget alert
reports spend above the budget. Google budgets only alert, never cap, so this is what
keeps Pulse at $0: the worst case is the API going offline, not a bill.

Triggered by the budget's Pub/Sub notifications (several a day).
"""

import base64
import json
import logging
import os
from typing import Any

import functions_framework
import google.auth
from google.auth.transport.requests import AuthorizedSession

PROJECT_ID = os.environ["PROJECT_ID"]
BILLING_INFO = f"https://cloudbilling.googleapis.com/v1/projects/{PROJECT_ID}/billingInfo"


def over_budget(notification: dict[str, Any]) -> bool:
    return float(notification.get("costAmount", 0)) > float(notification.get("budgetAmount", 0))


@functions_framework.cloud_event
def stop_billing(event: Any) -> None:
    notification = json.loads(base64.b64decode(event.data["message"]["data"]))
    if not over_budget(notification):
        return
    credentials, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-billing"]
    )
    session = AuthorizedSession(credentials)
    if not session.get(BILLING_INFO, timeout=30).json().get("billingEnabled"):
        return  # already off
    response = session.put(BILLING_INFO, json={"billingAccountName": ""}, timeout=30)
    response.raise_for_status()
    logging.error(
        "Billing disabled for %s: spend %s exceeded budget %s",
        PROJECT_ID,
        notification.get("costAmount"),
        notification.get("budgetAmount"),
    )
