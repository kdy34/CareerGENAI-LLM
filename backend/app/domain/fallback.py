"""Deterministic roadmap, projects and summary used when the AI is unavailable."""

from __future__ import annotations

from app.schemas.api import ProjectIdea, RoadmapPhase

# Category → a project idea that exercises it. Used to build fallback projects from gaps.
_PROJECTS_BY_CATEGORY: dict[str, tuple[str, str, str]] = {
    "genai": (
        "Document Q&A Assistant with Evaluation",
        "Build a retrieval-augmented assistant over a public document set, with an evaluation "
        "script that measures answer accuracy and a simple web UI.",
        "intermediate",
    ),
    "ml": (
        "End-to-End Prediction Pipeline",
        "Pick a public dataset, clean it, engineer features, compare models with "
        "cross-validation and write up the results in a reproducible notebook and report.",
        "intermediate",
    ),
    "deep_learning": (
        "Image or Text Classifier with Transfer Learning",
        "Fine-tune a pretrained model on a small public dataset and report precision/recall.",
        "intermediate",
    ),
    "mlops": (
        "Deployed Model API with Monitoring",
        "Serve a trained model behind an API in a container, add CI tests, logging and a basic "
        "drift or latency dashboard.",
        "advanced",
    ),
    "cloud": (
        "Serverless App on a Major Cloud",
        "Deploy a small app with managed storage and a database on a cloud provider, defined as "
        "code, with a cost estimate and teardown script.",
        "intermediate",
    ),
    "devops": (
        "CI/CD Pipeline for a Containerized Service",
        "Containerize a small service, add automated tests, image builds and deployment from a "
        "pipeline, and document rollback.",
        "intermediate",
    ),
    "data_engineering": (
        "Batch Data Pipeline into a Warehouse",
        "Ingest a public dataset on a schedule, transform it into clean tables and expose a "
        "small dashboard on top.",
        "intermediate",
    ),
    "analytics": (
        "Business Question Dashboard",
        "Answer one concrete business question with SQL and present it in an interactive "
        "dashboard with a short written recommendation.",
        "beginner",
    ),
    "backend": (
        "Production-Style REST API",
        "Build a documented REST API with authentication, tests, a relational database and "
        "migrations, then deploy it.",
        "intermediate",
    ),
    "frontend": (
        "Accessible Web App with Real Data",
        "Build a responsive web app that consumes a public API, with loading/error states and "
        "accessibility checks.",
        "beginner",
    ),
    "database": (
        "Data Model and Query Optimization Case Study",
        "Design a schema for a realistic domain, load sample data and document indexes that "
        "speed up the key queries.",
        "intermediate",
    ),
    "business": (
        "Requirements-to-Prototype Case Study",
        "Write a requirements document for a real process problem, build a lightweight prototype "
        "or dashboard and present the trade-offs.",
        "beginner",
    ),
}


def fallback_roadmap(missing_core: list[str], missing_nice: list[str]) -> list[RoadmapPhase]:
    phases: list[RoadmapPhase] = []
    if missing_core:
        chunk = missing_core[:5]
        phases.append(
            RoadmapPhase(
                phase=1,
                title="Close the core gaps",
                weeks=max(3, len(chunk) * 2),
                goal="Get working knowledge of the must-have skills for this target.",
                actions=[
                    f"Learn {s} from its official documentation and build a small exercise"
                    for s in chunk
                ],
                skills=chunk,
            )
        )
    if missing_nice:
        chunk = missing_nice[:5]
        phases.append(
            RoadmapPhase(
                phase=len(phases) + 1,
                title="Add differentiators",
                weeks=max(2, len(chunk)),
                goal="Pick up the nice-to-have skills that make your profile stand out.",
                actions=[f"Try {s} in a mini project and note what you learned" for s in chunk],
                skills=chunk,
            )
        )
    phases.append(
        RoadmapPhase(
            phase=len(phases) + 1,
            title="Portfolio and interview readiness",
            weeks=3,
            goal="Turn the new skills into visible proof and practice explaining it.",
            actions=[
                "Finish one portfolio project that uses at least three new skills",
                "Write a README with architecture, results and lessons learned",
                "Add measurable outcomes to your résumé bullets",
                "Practice explaining the project in 2 minutes",
            ],
            skills=(missing_core + missing_nice)[:6],
        )
    )
    return phases


def fallback_projects(gap_skills: list[str], category_of: dict[str, str]) -> list[ProjectIdea]:
    projects: list[ProjectIdea] = []
    used: set[str] = set()
    for skill in gap_skills:
        category = category_of.get(skill, "other")
        template = _PROJECTS_BY_CATEGORY.get(category)
        if not template or category in used:
            continue
        used.add(category)
        title, description, difficulty = template
        related = [s for s in gap_skills if category_of.get(s) == category][:4]
        projects.append(
            ProjectIdea(
                title=title, description=description, skills=related, difficulty=difficulty, weeks=3
            )
        )
        if len(projects) == 4:
            break
    if not projects:
        title, description, difficulty = _PROJECTS_BY_CATEGORY["backend"]
        projects.append(
            ProjectIdea(
                title=title,
                description=description,
                skills=gap_skills[:4],
                difficulty=difficulty,
                weeks=3,
            )
        )
    return projects


def fallback_summary(score: int, matched_count: int, missing_core: list[str]) -> str:
    gaps = ", ".join(missing_core[:3])
    text = (
        f"Your résumé shows evidence for {matched_count} relevant skills and a readiness score of "
        f"{score}/100 for this target."
    )
    if gaps:
        text += f" Focus first on the core gaps: {gaps}."
    else:
        text += " You cover the core requirements; strengthen the nice-to-have skills next."
    return text
