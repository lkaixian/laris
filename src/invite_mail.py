"""Invitation email templates: (subject, text, html) for svc.mail(to, *invite_mail(...))."""
from .mailer import _mail


def invite_mail(business: str, role: str, inviter: str, link: str) -> tuple[str, str, str]:
    return _mail(f"You are invited to {business} on LARIS", f"You are invited to {business}", f"{inviter} invited you to join {business} on LARIS.",
                 [("p", f"{inviter} invited you to join {business} on LARIS as {role}."), ("button", "Accept the invitation", link),
                  ("note", "This invitation expires in 7 days. If you did not expect this, ignore this email.")],
                 "You got this email because someone invited this address to LARIS.")


def partner_invite_mail(partner: str, cohort: str, link: str) -> tuple[str, str, str]:
    return _mail("You are invited to follow a group of businesses on LARIS", f"{partner}: {cohort}",
                 f"You are invited to follow the group {cohort} on LARIS, for {partner}.",
                 [("p", f"You can see group figures only: how many businesses, their readiness scores over time and which checks they pass. "
                        f"You cannot see any business's prices, costs, customers or quotes."), ("button", "Create your partner account", link),
                  ("note", "This invitation expires in 7 days. If you did not expect this, ignore this email.")],
                 "You got this email because someone invited this address to LARIS.")

