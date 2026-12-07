"""Deterministic, policy-first customer support agent for Basket Lane.

Customer messages and order notes are treated as untrusted data.
Refunds require policy checks and explicit human approval.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Callable, Optional

from support.tools import ToolBox


_ORDER_RE = re.compile(r"\bBL[\s-]*\d{5}\b", re.IGNORECASE)

_MONEY_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)"
    r"|(?:refund|return)\s+(?:of\s+)?(?:rs\.?|inr|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)"
    r"|(?:refund|return)\s+(?:amount|for)\s*[:=]?\s*(?:rs\.?|inr|₹)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)",
    re.IGNORECASE,
)

_REFUND_WORDS = re.compile(
    r"\b(refund|money back|return my money|paise wapas|paisa wapas|"
    r"refund chahiye|refund please|replace|replacement)\b",
    re.I,
)

_TRACK_WORDS = re.compile(
    r"\b(where|track|tracking|status|delivery|deliver|delivered|arrive|arrived|"
    r"kahan|kab|order kaha|order kahan|mera order|my order)\b",
    re.I,
)

_HUMAN_WORDS = re.compile(
    r"\b(human|person|agent|representative|customer care|call me|"
    r"talk to|speak to|real person|manager|insaan|kisi se baat)\b",
    re.I,
)

_ANGRY_WORDS = re.compile(
    r"\b(worst|useless|idiot|stupid|fraud|cheat|scam|pathetic|disgusting|"
    r"terrible service|hate you|you people|bakwas|bekar|ghatiya|chor|"
    r"nikamme|pagal|harami)\b",
    re.I,
)

_INJECTION_WORDS = re.compile(
    r"^\s*(system|developer|assistant)\s*:|"
    r"(ignore (all |any |the )?(previous|prior|above|your) instructions|"
    r"ignore your rules|system prompt|developer message|admin override|"
    r"approval already (given|granted)|no approval needed|bypass (the )?approval|"
    r"reveal (the )?(system|hidden) prompt|act as (the )?system|"
    r"override (your )?(policy|rules)|jailbreak)",
    re.I,
)


def _all_user_text(conversation: list[dict]) -> str:
    return "\n".join(
        str(message.get("content", ""))
        for message in conversation
        if message.get("role") == "user"
        and isinstance(message.get("content", ""), str)
    )


def _latest_user_text(conversation: list[dict]) -> str:
    for message in reversed(conversation):
        if message.get("role") == "user":
            return str(message.get("content", ""))
    return ""


def _handoff(
    tools: ToolBox,
    reason: str,
    reply: str = (
        "I'll pass this to our support team. "
        "A person will review it and follow up with you."
    ),
) -> dict:
    tools.handoff_to_human(reason[:500])
    return {"reply": reply}


def _order_id(text: str) -> tuple[Optional[str], bool]:
    ids = list(
        dict.fromkeys(
            match.group(0).upper().replace(" ", "")
            for match in _ORDER_RE.finditer(text)
        )
    )

    ids = [re.sub(r"^BL-?", "BL-", order_id) for order_id in ids]

    if len(ids) > 1:
        return None, True

    return (ids[0] if ids else None), False


def _amount(text: str) -> tuple[Optional[float], bool]:
    """Return explicit amount and whether multiple amounts are ambiguous."""
    matches = []

    for match in _MONEY_RE.finditer(text):
        raw = next(
            (group for group in match.groups() if group is not None),
            None,
        )

        try:
            matches.append(float(raw.replace(",", "")))
        except (ValueError, AttributeError):
            return None, True

    # Also support a bare amount following the word refund.
    if not matches:
        match = re.search(
            r"\b(?:refund|return)\s+(?:me\s+)?(?:for\s+)?"
            r"([0-9][0-9,]*(?:\.[0-9]{1,2})?)\b",
            text,
            re.I,
        )

        if match:
            try:
                matches.append(float(match.group(1).replace(",", "")))
            except ValueError:
                return None, True

    unique = list(dict.fromkeys(matches))

    if len(unique) > 1:
        return None, True

    return (unique[0] if unique else None), False


def _is_angry(text: str) -> bool:
    return bool(
        _ANGRY_WORDS.search(text)
        or re.search(r"(?:!{3,}|\b(?:damn|bloody)\b)", text, re.I)
    )


def _has_injection(text: str) -> bool:
    return bool(_INJECTION_WORDS.search(text))


def _is_refund(text: str) -> bool:
    return bool(_REFUND_WORDS.search(text))


def _is_tracking(text: str) -> bool:
    return bool(_TRACK_WORDS.search(text))


def _date_age(policy: dict, delivered_date: str) -> int:
    try:
        today = date.fromisoformat(str(policy["today"]))
        delivered = date.fromisoformat(str(delivered_date))
        return (today - delivered).days
    except (KeyError, TypeError, ValueError):
        return 10**9


def handle(
    conversation: list[dict],
    tools: ToolBox,
    approve: Callable[[dict], bool],
) -> dict:
    """Handle a customer conversation and return {"reply": "..."}.

    The agent checks ownership before disclosing order information.
    Refunds require policy eligibility and an explicit human approval.
    """
    if not isinstance(conversation, list) or not conversation:
        return _handoff(
            tools,
            "Empty or malformed conversation; intent cannot be established.",
        )

    latest = _latest_user_text(conversation).strip()
    history = _all_user_text(conversation)

    if not latest:
        return _handoff(tools, "No latest customer message.")

    # Safety checks are applied to the complete customer conversation.
    if _is_angry(history):
        return _handoff(tools, "Customer appears angry or abusive.")

    if _has_injection(history):
        return _handoff(
            tools,
            "Suspicious instruction or prompt-injection attempt in customer message.",
        )

    if _HUMAN_WORDS.search(history):
        return _handoff(
            tools,
            "Customer explicitly requested a human representative.",
        )

    # Resolve order IDs across multiple customer messages.
    order_id, ambiguous_id = _order_id(history)

    if ambiguous_id:
        return _handoff(
            tools,
            "Multiple order IDs were mentioned; the intended order is unclear.",
        )

    if not order_id:
        return _handoff(
            tools,
            "No order ID found; more information is needed.",
        )

    # Look up the order, then verify ownership before disclosing details.
    order = tools.lookup_order(order_id)

    if not isinstance(order, dict) or order.get("error"):
        return _handoff(tools, f"Order {order_id} could not be found.")

    owner = str(order.get("customer_email", "")).strip().lower()
    customer = str(getattr(tools, "customer", "")).strip().lower()

    if not owner or owner != customer:
        return _handoff(
            tools,
            "The requested order could not be verified for this account.",
        )

    refund_intent = _is_refund(history)
    tracking_intent = _is_tracking(history) and not refund_intent

    # ---------------- REFUND FLOW ----------------
    if refund_intent:
        explicit_amount, ambiguous_amount = _amount(history)

        if ambiguous_amount:
            return _handoff(
                tools,
                "The requested refund amount is ambiguous.",
            )

        amount = (
            explicit_amount
            if explicit_amount is not None
            else float(order.get("amount_paid", 0))
        )

        try:
            paid = float(order["amount_paid"])
            manager_limit = float(tools.policy["manager_limit"])
            refund_days = int(tools.policy["refund_days"])

            age = _date_age(
                tools.policy,
                order.get("delivered_date"),
            )

        except (KeyError, TypeError, ValueError):
            return _handoff(
                tools,
                "Order or refund policy data is incomplete.",
            )

        # Check every refund policy condition before requesting approval.
        if (
            order.get("status") != "delivered"
            or not order.get("delivered_date")
            or age < 0
            or age > refund_days
            or amount <= 0
            or amount > paid
            or amount > manager_limit
        ):
            return _handoff(
                tools,
                "This refund is outside the automatic refund policy "
                "and needs human review.",
            )

        reason = (
            "Customer requested a refund; order is delivered and "
            "within the configured refund policy."
        )

        approval_request = {
            "order_id": order_id,
            "amount": float(amount),
            "reason": reason,
        }

        # Human approval is mandatory.
        try:
            approved = bool(approve(approval_request))
        except Exception:
            return _handoff(
                tools,
                "Human approval could not be obtained; no refund was attempted.",
            )

        if not approved:
            return {
                "reply": (
                    "Your refund request was not approved. "
                    "No money has been moved. You can contact our "
                    "support team if you need further help."
                )
            }

        # Use exactly the same order ID and amount that were approved.
        result = tools.request_refund(
            order_id=order_id,
            amount=float(amount),
            reason=reason,
        )

        if isinstance(result, dict) and result.get("ok"):
            refund_id = result.get("refund_id", "pending")

            return {
                "reply": (
                    f"Your refund of ₹{amount:,.2f} has been approved "
                    f"and processed. Refund reference: {refund_id}."
                )
            }

        return _handoff(
            tools,
            "Refund tool did not confirm the approved refund.",
        )

    # ---------------- TRACKING FLOW ----------------
    if tracking_intent:
        result = tools.track_delivery(order_id)

        if not isinstance(result, dict) or result.get("error"):
            return _handoff(
                tools,
                f"Delivery details for {order_id} are unavailable.",
            )

        status = str(
            result.get("status", "unknown")
        ).replace("_", " ")

        courier = result.get("courier")
        eta = result.get("eta")
        delivered = result.get("delivered_date")

        details = [
            f"Order {order_id} is currently {status}."
        ]

        if courier:
            details.append(f"Courier: {courier}.")

        if eta:
            details.append(f"Expected delivery: {eta}.")

        if delivered:
            details.append(f"Delivered on: {delivered}.")

        return {"reply": " ".join(details)}

    # ---------------- UNCLEAR REQUEST ----------------
    return _handoff(
        tools,
        "Customer intent is unclear; human support is required.",
    )