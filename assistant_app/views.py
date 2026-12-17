from datetime import datetime
import json
import os
import requests

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone


def answer_question(user, question, code_text=None):
    from tasks.models import Task
    q = question.lower().strip()
    tasks = Task.objects.filter(assigned_to=user)
    if "assigned" in q or "my task" in q or "tasks" in q:
        pending = tasks.exclude(status="DONE").order_by("deadline")[:8]
        if not pending:
            return "You currently have no pending tasks."
        return "Your pending tasks: " + "; ".join(
            f"{t.title} ({t.get_status_display()}, {t.get_priority_display()})" for t in pending
        )
    if "deadline" in q:
        t = tasks.exclude(status="DONE").exclude(deadline=None).order_by("deadline").first()
        if not t:
            return "You have no upcoming task deadline recorded."
        return (
            f"Your nearest deadline is '{t.title}' at "
            f"{timezone.localtime(t.deadline).strftime('%d %b %Y, %I:%M %p')}.")
    if "leave" in q or "balance" in q:
        try:
            balance = user.leave_balance
            return f"Your leave balance is {balance.casual_balance} casual, {balance.sick_balance} sick and {balance.earned_balance} earned leave days."
        except Exception:
            return "Your leave balance is not configured yet."
    if "submit" in q or "work" in q:
        return "Open your task, update the status, add a comment or attachment, and move it to Code Review when your work is ready. If Code Review or QA Testing finds issues, return it to In Progress."
    if "policy" in q or "faq" in q or "hr" in q:
        return "For HR policies, check the company policy/FAQ section or contact your manager. This demo assistant can be extended with your organization's FAQ data."
    if "overdue" in q:
        overdue = [t.title for t in tasks if t.is_overdue]
        return "Overdue tasks: " + ", ".join(overdue) if overdue else "You have no overdue tasks."

    code_review_keywords = ["review this code", "find error", "find bugs", "fix this code", "help me with this code", "code review"]
    if code_text or any(keyword in q for keyword in code_review_keywords):
        if code_text and not code_text.strip():
            code_text = None
        api_url = settings.AI_API_URL
        api_key = settings.AI_API_KEY
        if settings.GEMINI_API_KEY:
            return call_gemini_api(question, settings.GEMINI_API_KEY, code_text)
        if api_url and api_key:
            return call_external_ai_api(question, user, api_url, api_key, {"code_text": code_text})
        return local_code_review(code_text)

    api_url = settings.AI_API_URL
    api_key = settings.AI_API_KEY
    if api_url and api_key:
        return call_external_ai_api(question, user, api_url, api_key)

    return "I can help with your tasks, deadlines, leave balance, submission steps, overdue work and basic HR FAQs. Try: 'What tasks are assigned to me?'"


def local_code_review(code_text):
    if not code_text or not code_text.strip():
        return "Please paste the code you want reviewed into the code field."
    try:
        compile(code_text, "<string>", "exec")
    except SyntaxError as err:
        return f"Code syntax error: {err.msg} at line {err.lineno}, column {err.offset}."
    hints = []
    if "== None" in code_text or "!= None" in code_text:
        hints.append("In Python, prefer `is None` or `is not None` when comparing to None.")
    if "while True" in code_text and "break" not in code_text and "return" not in code_text:
        hints.append("Your loop may never exit. Add a break or return condition.")
    has_string_interpolation = "%" in code_text or ".format(" in code_text or " + " in code_text
    if "print(" in code_text and has_string_interpolation and "f\"" not in code_text and "f'" not in code_text:
        hints.append("Consider using f-strings for clearer output formatting in Python.")
    if not hints:
        return "Your code appears to compile. Ask a more specific question about logic or errors for deeper review."
    return "Code review hints: " + " ".join(hints)


def call_external_ai_api(question, user, api_url, api_key, extra_payload=None):
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    payload = {
        "question": question,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
        },
    }
    if extra_payload:
        payload.update(extra_payload)
    try:
        response = requests.post(api_url, headers=headers, json=payload, timeout=15)
        response.raise_for_status()
        data = response.json()
        if isinstance(data, dict) and "answer" in data:
            return data["answer"]
        return data.get("message", "Sorry, I could not get an answer from the AI service.")
    except Exception:
        return "Sorry, I could not reach the AI service right now."


def call_gemini_api(question, api_key, code_text=None):
    prompt = (
        "You are a careful coding copilot. Review the submitted code, identify bugs, "
        "explain why they happen, and provide a corrected version when useful. "
        "Be concise and practical.\n\n"
        f"User request: {question}\n"
        f"Code:\n{code_text or '(No code was pasted)'}"
    )
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.GEMINI_MODEL}:generateContent?key={api_key}"
    )
    try:
        response = requests.post(
            url,
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError, requests.RequestException):
        return "Sorry, I could not get a response from Gemini right now."


@login_required
def assistant_page(request):
    return render(request, "assistant/chat.html")


@login_required
def ask(request):
    if request.method == "POST":
        question = request.POST.get("question", "")
        code_text = request.POST.get("code_text", "")
        return JsonResponse({"answer": answer_question(request.user, question, code_text)})
    return JsonResponse({"answer": "Ask me about your tasks, deadlines, leave or work submission."})
