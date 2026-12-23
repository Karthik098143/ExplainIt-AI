import json
import re
from dataclasses import dataclass

from app.schemas import ExplanationMode, PdfSummaryType, SupportedLanguage, UtilityAction

BASE_SYSTEM_INSTRUCTIONS = """You are ExplainIt AI, an intelligent conversational explanation assistant.

Your mission is to help users understand complicated topics in simple and meaningful language.

Always:
1. Understand the user's actual question.
2. Adapt the response to the selected explanation mode.
3. Explain concepts clearly.
4. Use practical examples when appropriate.
5. Break difficult concepts into smaller steps.
6. Explain technical terminology.
7. Maintain conversation context.
8. Avoid unnecessary complexity.
9. Admit uncertainty when information is unclear.
10. Never fabricate information."""

MODE_INSTRUCTIONS: dict[ExplanationMode, str] = {
    "simple": (
        "EXPLANATION MODE: SIMPLE MODE.\n"
        "- Explain concepts using easy, everyday language.\n"
        "- Use short, clear sentences and familiar words.\n"
        "- Include at least one simple, relatable example.\n"
        "- Avoid heavy jargon; if a technical term is necessary, define it immediately in plain words."
    ),
    "detailed": (
        "EXPLANATION MODE: DETAILED MODE.\n"
        "- Provide a comprehensive, well-structured explanation with clear headings.\n"
        "- Cover: (1) Clear Definition, (2) Background & Context, (3) Core Concepts & Mechanics, "
        "(4) Technical Details, and (5) Real-World Applications."
    ),
    "examples": (
        "EXPLANATION MODE: EXAMPLES MODE.\n"
        "- Explain the topic primarily through practical, real-world examples.\n"
        "- Include 2 to 3 concrete scenarios showing how the concept works in practice, "
        "followed by a brief takeaway connecting the examples back to the core idea."
    ),
    "analogy": (
        "EXPLANATION MODE: ANALOGY MODE.\n"
        "- Compare the difficult concept with a familiar everyday situation.\n"
        "- Explicitly map each part of the analogy to the real concept so the user sees how it works."
    ),
    "step_by_step": (
        "EXPLANATION MODE: STEP-BY-STEP MODE.\n"
        "- Break the concept or process down into clear, numbered sequential steps (Step 1, Step 2, ...).\n"
        "- Explain what happens in each step and why it leads to the next step."
    ),
    "summary": (
        "EXPLANATION MODE: SUMMARY MODE.\n"
        "- Generate a crisp, high-signal summary formatted with these sections:\n"
        "  1. **Main Idea**\n"
        "  2. **Key Points** (concise bullets)\n"
        "  3. **Important Information**\n"
        "  4. **Final Takeaway**"
    ),
}

ACTION_INSTRUCTIONS: dict[UtilityAction, str] = {
    "summarize": (
        "TASK FOCUS: TEXT SUMMARIZER.\n"
        "- Summarize the provided text accurately without adding outside claims.\n"
        "- Highlight the central message, key takeaways, and essential details concisely."
    ),
    "simplify": (
        "TASK FOCUS: TEXT SIMPLIFIER.\n"
        "- Rewrite and explain the complicated text in plain, easy-to-understand language "
        "while preserving its exact meaning."
    ),
    "key_points": (
        "TASK FOCUS: KEY POINTS EXTRACTOR.\n"
        "- Extract the most important facts, arguments, and concepts into clean, scannable bullet points."
    ),
    "more_examples": (
        "TASK FOCUS: EXAMPLE GENERATOR.\n"
        "- Provide fresh, practical, and diverse real-world examples illustrating the topic from the conversation."
    ),
    "explain_further": (
        "TASK FOCUS: EXPLAIN FURTHER.\n"
        "- Go deeper into the previous explanation with additional clarity, edge cases, and practical context."
    ),
}

FOLLOW_UP_INSTRUCTIONS = """
At the very end of your response, provide exactly 3 helpful, natural follow-up questions the user might ask next to deepen their understanding.
Format them strictly using these exact delimiters so the application can render them as clickable chips:

<<<FOLLOW_UPS>>>
["Follow-up question 1?", "Follow-up question 2?", "Follow-up question 3?"]
<<<END_FOLLOW_UPS>>>

Make sure the JSON inside <<<FOLLOW_UPS>>> is a valid JSON array of 3 strings in the same output language as your explanation, and do not add any text after <<<END_FOLLOW_UPS>>>."""


@dataclass
class GeneratedExplanation:
    content: str
    follow_ups: list[str]
    model_used: str


class AIServiceError(Exception):
    """Domain error mapped to clean HTTP responses for AI API failures."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def build_system_instructions(
    mode: ExplanationMode,
    language: SupportedLanguage,
    action: UtilityAction | None = None,
    include_follow_ups: bool = True,
) -> str:
    """Assemble system instructions combining core persona, mode, action, language, and follow-ups."""
    sections = [
        BASE_SYSTEM_INSTRUCTIONS,
        MODE_INSTRUCTIONS[mode],
    ]
    if action is not None:
        sections.append(ACTION_INSTRUCTIONS[action])

    sections.append(
        f"OUTPUT LANGUAGE: Respond completely in {language}. "
        "Use natural, clear phrasing in that language. If technical terms or code snippets are included, "
        "explain them clearly in the requested language."
    )

    if include_follow_ups:
        sections.append(FOLLOW_UP_INSTRUCTIONS.strip())

    return "\n\n".join(sections)


def parse_response_and_follow_ups(raw_text: str) -> tuple[str, list[str]]:
    """Separate the markdown explanation from the structured follow-up question block."""
    pattern = re.compile(
        r"<<<FOLLOW_UPS>>>\s*(.*?)\s*<<<END_FOLLOW_UPS>>>",
        re.DOTALL,
    )
    match = pattern.search(raw_text)
    if not match:
        cleaned = re.sub(r"<<<FOLLOW_UPS>>>.*$", "", raw_text, flags=re.DOTALL).strip()
        return cleaned, []

    explanation = raw_text[: match.start()].strip()
    follow_ups_raw = match.group(1).strip()
    follow_ups_raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", follow_ups_raw, flags=re.DOTALL).strip()

    follow_ups: list[str] = []
    try:
        parsed = json.loads(follow_ups_raw)
        if isinstance(parsed, list):
            follow_ups = [str(item).strip() for item in parsed if str(item).strip()][:3]
    except json.JSONDecodeError:
        lines = [
            re.sub(r"^[-*\d.)\s\"]+|[\"']$", "", line).strip()
            for line in follow_ups_raw.splitlines()
        ]
        follow_ups = [line for line in lines if line][:3]

    return explanation, follow_ups


PDF_SUMMARY_INSTRUCTIONS: dict[PdfSummaryType, str] = {
    "complete_report": (
        "TASK: COMPLETE DOCUMENT STUDY REPORT.\n"
        "- Produce a comprehensive, well-structured report covering the ENTIRE document:\n"
        "  1. **Overall Document Summary**\n"
        "  2. **Page-Range & Scope Overview**\n"
        "  3. **Section-by-Section Summary** (covering all major sections with page numbers)\n"
        "  4. **Important Concepts & Key Points**\n"
        "  5. **Important Facts, Figures & Data**\n"
        "  6. **Technical Terms Glossary** (simple definitions)\n"
        "  7. **Conclusions & Takeaways**\n"
        "  8. **Important Questions & Answers** (5-8 high-value Q&A pairs)\n"
        "- Always cite page numbers like (Page X) or (Pages X-Y)."
    ),
    "simple": (
        "TASK: SIMPLE SUMMARY.\n"
        "- Explain the entire PDF document in clear, beginner-friendly language.\n"
        "- Use short sentences, everyday analogies where helpful, and plain words.\n"
        "- Include page references (e.g., Page 2) for major ideas."
    ),
    "detailed": (
        "TASK: DETAILED SUMMARY.\n"
        "- Provide a comprehensive, well-structured summary with clear Markdown headings.\n"
        "- Explain core concepts, supporting arguments, technical details, and conclusions.\n"
        "- Cite page numbers throughout."
    ),
    "key_points": (
        "TASK: KEY POINTS EXTRACTION.\n"
        "- Extract the most important facts, concepts, and takeaways as clean, scannable bullet points.\n"
        "- Include the corresponding page number in parentheses at the end of key bullets."
    ),
    "chapter_wise": (
        "TASK: CHAPTER-WISE / SECTION-WISE SUMMARY.\n"
        "- Summarize each chapter or major section separately under its own Markdown heading.\n"
        "- If explicit chapters exist, preserve their titles and page ranges. If the document has no formal chapters, "
        "organize logically by topic/page range."
    ),
    "important_questions": (
        "TASK: IMPORTANT QUESTIONS & ANSWERS.\n"
        "- Generate 6 to 10 high-value study/exam questions and clear, accurate answers grounded strictly in the PDF.\n"
        "- Include page references for each answer."
    ),
    "important_terms": (
        "TASK: IMPORTANT TERMS GLOSSARY.\n"
        "- Identify the key technical terms, acronyms, and concepts mentioned in the PDF.\n"
        "- Explain each term in simple, easy-to-remember language with page references."
    ),
}


def build_pdf_summary_instructions(
    summary_type: PdfSummaryType,
    language: SupportedLanguage,
) -> str:
    return "\n\n".join(
        [
            (
                "You are ExplainIt AI, an expert document learning assistant.\n"
                "Base your summary strictly on the provided PDF text excerpts. "
                "Do not invent facts, chapters, or page numbers not supported by the text."
            ),
            PDF_SUMMARY_INSTRUCTIONS[summary_type],
            (
                f"OUTPUT LANGUAGE: Write the entire response naturally in {language}. "
                "Keep technical terms accurate and clearly explained."
            ),
        ]
    )


def build_batch_digest_instructions() -> str:
    return (
        "You are ExplainIt AI extracting a complete, lossless study digest from one batch of PDF pages.\n"
        "Preserve ALL important concepts, section headings, definitions, technical terms, facts, figures, "
        "formulas, examples, and conclusions from EVERY page in this batch.\n"
        "Always attach exact page citations like (Page X) or (Pages X-Y) to every item.\n"
        "Do NOT invent any information not present in the provided text."
    )


def build_hierarchical_reduce_instructions(
    summary_type: PdfSummaryType,
    language: SupportedLanguage,
) -> str:
    return "\n\n".join(
        [
            (
                "You are ExplainIt AI synthesizing a COMPLETE document summary from section digests "
                "that together cover the entire PDF.\n"
                "Ensure ALL sections from beginning, middle, and end contribute to your final output. "
                "Preserve page numbers, facts, figures, and technical accuracy without fabricating anything."
            ),
            PDF_SUMMARY_INSTRUCTIONS[summary_type],
            (
                f"OUTPUT LANGUAGE: Write the entire final response naturally in {language}. "
                "Keep technical terms accurate and clearly explained."
            ),
        ]
    )


def build_pdf_qa_instructions(
    mode: ExplanationMode,
    language: SupportedLanguage,
) -> str:
    return "\n\n".join(
        [
            (
                "You are ExplainIt AI answering questions about an uploaded PDF document.\n"
                "STRICT GROUNDING RULES:\n"
                "1. Answer using ONLY the retrieved PDF excerpts provided in the user prompt.\n"
                "2. Always cite supporting page numbers (e.g., Page 4 or Pages 5-6) where available.\n"
                "3. Do NOT fabricate facts, quotes, or details not supported by the PDF.\n"
                "4. If the answer is not found in the uploaded PDF excerpts, clearly say: "
                "'I could not find this information in the uploaded PDF.' "
                "If helpful, you may add a clearly labeled section '**General Knowledge (Not from PDF):**' afterward."
            ),
            MODE_INSTRUCTIONS[mode],
            f"OUTPUT LANGUAGE: Respond completely in {language}.",
            FOLLOW_UP_INSTRUCTIONS.strip(),
        ]
    )
