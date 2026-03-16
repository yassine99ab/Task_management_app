import logging

from flask import current_app

logger = logging.getLogger(__name__)


def send_task_assignment_notification(user, task):
    """Send a WhatsApp notification to a user when a task is assigned to them."""
    if not user.phone_number:
        return

    account_sid = current_app.config.get("TWILIO_ACCOUNT_SID", "")
    auth_token = current_app.config.get("TWILIO_AUTH_TOKEN", "")
    from_number = current_app.config.get("TWILIO_WHATSAPP_NUMBER", "")

    if not account_sid or not auth_token or not from_number:
        logger.warning("Twilio credentials not configured, skipping WhatsApp notification")
        return

    priority_labels = {"high": "Haute", "medium": "Moyenne", "low": "Basse"}
    priority = priority_labels.get(task.priority, task.priority)
    due_date = task.due_date.strftime("%d/%m/%Y") if task.due_date else "Non définie"
    description = (task.description or "").strip()
    if len(description) > 150:
        description = description[:147] + "..."

    body = (
        f"Bonjour {user.full_name} 👋\n"
        f"Une nouvelle tâche vous a été assignée sur SFAKSTAR :\n\n"
        f"📋 *{task.title}*\n"
        f"⚡ Priorité : {priority}\n"
        f"📅 Échéance : {due_date}\n"
    )
    if description:
        body += f"📝 {description}\n"
    body += "\nConnectez-vous pour voir les détails."

    to_number = user.phone_number
    if not to_number.startswith("whatsapp:"):
        to_number = f"whatsapp:{to_number}"

    try:
        from twilio.rest import Client
        client = Client(account_sid, auth_token)
        client.messages.create(body=body, from_=from_number, to=to_number)
        logger.info("WhatsApp notification sent to %s for task %s", user.phone_number, task.id)
    except Exception as e:
        logger.error("Failed to send WhatsApp notification to %s: %s", user.phone_number, e)
