from django.shortcuts import render
from .data import CHAT, DEBATE, EVIDENCE, JUDGEMENT, TOPICS, WALKTHROUGH

SECTIONS = {"overview", "chat", "debate", "judge", "evidence", "guide", "topics"}

def demo_home(request):
    section = request.GET.get("view", "overview").strip().lower()
    if section not in SECTIONS:
        section = "overview"
    selected_topic = request.GET.get("topic", "ai-education")
    topic = next((item for item in TOPICS if item["slug"] == selected_topic), TOPICS[0])
    return render(request, "demos/demo.html", {
        "section": section,
        "sections": [
            ("overview", "Overview"), ("chat", "Demo chat"),
            ("debate", "Full debate"), ("judge", "Judge decision"),
            ("evidence", "Evidence review"), ("guide", "Walkthrough"),
            ("topics", "Topic library"),
        ],
        "chat": CHAT, "debate": DEBATE, "judgement": JUDGEMENT,
        "evidence": EVIDENCE, "walkthrough": WALKTHROUGH,
        "topics": TOPICS, "selected_topic": topic,
    })
