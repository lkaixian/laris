"""Invitation email templates: (subject, text, html) for svc.mail(to, *invite_mail(...))."""
from .mailer import _mail, words


def invite_mail(business: str, role: str, inviter: str, link: str, lang: str | None = None) -> tuple[str, str, str]:
    """In the inviter's language: we do not know the other person's yet."""
    lang, say = words("invite", lang, biz=business, role=role, who=inviter)
    return _mail(say("s"), say("t"), say("p"), [("p", say("a")), ("button", say("go"), link), ("note", say("n"))], say("f"), lang=lang)


def partner_invite_mail(partner: str, cohort: str, link: str) -> tuple[str, str, str]:
    return _mail("You are invited to follow a group of businesses on LARIS", f"{partner}: {cohort}",
                 f"You are invited to follow the group {cohort} on LARIS, for {partner}.",
                 [("p", f"You can see group figures only: how many businesses, their readiness scores over time and which checks they pass. "
                        f"You cannot see any business's prices, costs, customers or quotes."), ("button", "Create your partner account", link),
                  ("note", "This invitation expires in 7 days. If you did not expect this, ignore this email.")],
                 "You got this email because someone invited this address to LARIS.")

