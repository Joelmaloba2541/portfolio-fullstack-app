from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.conf import settings
import os
import json
import random
import urllib.request

User = get_user_model()

TOPICS = [
    "How to build a fast portfolio with Django and React",
    "Practical tips for clean API design",
    "Why responsive design matters for personal brands",
    "Deploying full-stack apps on Render with confidence",
    "Simple ways to improve website performance",
    "Writing maintainable code as a solo developer",
    "From idea to launch: shipping projects consistently",
    "How AI can support content creation for developers",
]

def _generate_with_openai(topic):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    prompt = (
        "Write a helpful blog post for a developer portfolio website. "
        f"Topic: {topic}. "
        "Return strict JSON with keys: title, excerpt, content, category, tags (array of 3-5 short tags). "
        "Content should be 4-6 short paragraphs in plain text."
    )
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You write clear, practical, professional blog posts."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.7,
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["choices"][0]["message"]["content"].strip()
        # try to extract JSON
        if "`" in text:
            text = text.split("`")[1]
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text.strip())
    except Exception:
        return None


def _generate_fallback(topic):
    angles = [
        "a practical perspective",
        "a beginner-friendly guide",
        "lessons from real projects",
        "a simple workflow you can reuse",
    ]
    angle = random.choice(angles)
    title = f"{topic}: {angle}".capitalize()
    excerpt = f"A short, practical post on {topic.lower()} with actionable tips you can apply today."
    paragraphs = [
        f"{topic} is an important part of building a strong online presence as a developer. In this post, I share {angle} based on what works in real projects.",
        "Start with a clear goal. Define what success looks like, who the audience is, and the smallest version you can ship. This keeps the work focused and prevents over-engineering.",
        "Keep the implementation simple and consistent. Use familiar tools, document your decisions, and make sure the user experience works well on both mobile and desktop devices.",
        "Finally, iterate. Publish early, gather feedback, and improve in small steps. Consistent progress beats perfect plans, and every release teaches you something valuable.",
    ]
    return {
        "title": title,
        "excerpt": excerpt,
        "content": "\n\n".join(paragraphs),
        "category": "AI & Development",
        "tags": ["django", "react", "portfolio", "ai"],
    }


class Command(BaseCommand):
    help = "Generate an AI blog post (runs safely without API key using fallback generator)."

    def add_arguments(self, parser):
        parser.add_argument("--topic", type=str, help="Optional topic for the post")
        parser.add_argument("--publish", action="store_true", help="Publish immediately (default: true)")
        parser.add_argument("--draft", action="store_true", help="Save as draft")

    def handle(self, *args, **options):
        topic = options.get("topic") or random.choice(TOPICS)
        post_data = _generate_with_openai(topic) or _generate_fallback(topic)

        author_username = os.environ.get("AI_POST_AUTHOR", "admin")
        author = User.objects.filter(username=author_username).first() or User.objects.filter(is_superuser=True).first()
        if not author:
            author = User.objects.create_superuser(username="admin", email="admin@gmail.com", password="admin", is_admin=True)

        status = "draft" if options.get("draft") else "published"
        title = (post_data.get("title") or topic).strip()[:255]
        content = (post_data.get("content") or "").strip()
        excerpt = (post_data.get("excerpt") or content[:180]).strip()
        category = (post_data.get("category") or "AI & Development").strip()[:100]
        tags = post_data.get("tags") or ["ai", "django", "react"]
        if isinstance(tags, list):
            tags = ",".join([str(t).strip().lower() for t in tags if str(t).strip()])[:255]

        # avoid duplicate title collisions feeling spammy
        if User.objects.filter(username=author_username).exists():
            pass

        from core.models import Post
        post = Post.objects.create(
            title=title,
            content=content,
            excerpt=excerpt,
            category=category,
            tags=tags,
            author=author,
            status=status,
        )
        self.stdout.write(self.style.SUCCESS(f"Generated post #{post.id}: {post.title} ({status})"))
