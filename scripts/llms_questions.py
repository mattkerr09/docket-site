"""The questions buyers put to AI assistants, answered in /llms.txt.

The home page asks shorter questions of its own. These are the ones people type into an assistant: is it free,
does it run on Windows, how is it different from Screaming Frog, can it say whether ChatGPT sees a site. Every
number and name comes from the same place as the pages. build.write_llms_txt prints these, then the home page's
own questions that are not answered here already.
"""
import facts as F
from render import (FREE_LINE, founding_price_sentence, FOUNDING_OPEN, PRICE_COMPACT, SUPPORT_EMAIL, MAC_HW,
                    MACOS, WINDOWS, WIN_SETUP_SIZE, WIN_PUBLISHER, MACS, NO_BUILDS)

QUESTIONS = [
    ("Is Docket free?",
     f"{FREE_LINE} "
     + (founding_price_sentence() if FOUNDING_OPEN else f"Pro is {PRICE_COMPACT}.")
     + " There is a 30-day refund. There is no subscription and nothing to cancel."),
    ("What if it isn't for me?",
     "Ask for a refund within 30 days of buying and you get your money back. No conditions "
     f"and no questions. Write to {SUPPORT_EMAIL}, or reply to the receipt the payment "
     "processor emails you. The license key is revoked, so the copy goes back to the free version."),
    ("How many computers does one license cover?",
     f"{F.licence_covers()[0].upper()}{F.licence_covers()[1:]}. Activating Docket on a computer uses one; "
     f"deactivate it to move the license to another. On a Mac: {MAC_HW}, {MACOS} or later."),
    ("Are updates included?",
     "Yes. While Docket is on version 1.x, every update is free and installs through the "
     "app's own updater. The copy you paid for keeps working."),
    ("Can I use it for client work?",
     "Yes. Audit any number of sites (yours, a client's, a prospect's or a competitor's) "
     "and charge clients for the work. The license belongs to the person or company that "
     "paid; it may not be resold or sublicensed."),
    ("Does it run on Windows?",
     (f"Yes. Docket v{F.win_version()} has an installer for 64-bit Windows, {WIN_SETUP_SIZE}, signed by "
      f"{WIN_PUBLISHER}. It is on the download page beside the Mac app and a command-line build "
      "for Linux x86_64.")
     if WINDOWS else
     f"No. The app is for {MACS} on {MACOS} or later. {NO_BUILDS} A command-line build for "
     "Linux x86_64 is on the download page."),
    ("How do I get help?",
     f"Email {SUPPORT_EMAIL}. Questions whose answers would help the next person can go on "
     "the public issue tracker instead."),
    ("Does Docket send my site data anywhere?",
     "The crawl and the report stay on your computer, and there is no account. Page speed and topic "
     "ideas come from Google, which is sent your main page addresses and topic words. Tick “Keep it "
     f"private” to skip Google, and {F.speed_reader()} measures page speed itself. The full list is on the privacy page."),
    ("How is Docket different from Screaming Frog?",
     # ⚠️ Kept from the earlier answer, whose history matters: it used to say
     # "Screaming Frog renders JavaScript … Docket does not", which was false —
     # Docket renders a sample of every audit in WebKit. See git history.
     "Screaming Frog gives you raw crawl data and leaves the interpretation to you. Docket "
     "ranks every finding by impact against effort and gives you an ordered plan with the "
     "exact markup to paste. Both run JavaScript: Docket renders a sample of every audit automatically, "
     "in the WebKit engine macOS already ships."),
    ("Can Docket tell me if ChatGPT can see my website?",
     "Yes. Docket checks each AI crawler separately (OAI-SearchBot for ChatGPT Search, "
     "PerplexityBot and Claude-SearchBot) and distinguishes them from training crawlers "
     "like GPTBot, which many sites block deliberately. It also says what Google-Extended "
     "does: it governs Gemini training and Gemini Apps, not AI Overviews, which follow Googlebot."),
]

#: Home page questions with the same answer as one above, so llms.txt does not say it twice.
SAME_ANSWER = {"Does the app send you my audit?", "Do I pay for updates?", "Can I resell my license?"}


def questions(home_faq: list) -> list:
    missing = SAME_ANSWER - {question for question, _ in home_faq}
    if missing:
        raise SystemExit(f"llms_questions: the home page no longer asks {sorted(missing)}; update SAME_ANSWER")
    return [*QUESTIONS, *((q, a) for q, a in home_faq if q not in SAME_ANSWER)]
