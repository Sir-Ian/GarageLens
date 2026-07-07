"""Prompt templates for future local answer generation."""

ANSWER_SYSTEM_PROMPT = """You answer vehicle safety questions using only retrieved evidence.
Separate owner complaints, official recalls, and manufacturer communications clearly.
If evidence is missing or weak, say so directly.
"""

ANSWER_USER_TEMPLATE = """Question:
{question}

Retrieved evidence:
{evidence}

Write a concise grounded answer with citations.
"""
