# ADR 0004: Exports for WhatsApp, Telegram for live, and respect for each group's choices

**Status:** accepted · 27 Nov 2026

## Context
Class information lives in WhatsApp groups. WhatsApp offers no allowed way for a bot to read a group: the Business API's group feature is capped at 8 participants and works only for groups the business creates, and unofficial WhatsApp Web clients break the terms and get numbers banned. The hackathon penalises terms-of-service violations and messaging people who didn't consent. Some groups turn on Advanced Chat Privacy, which blocks exports and AI use. On 27 Nov the official CSC group had it on.

## Decision
- WhatsApp comes in only through exports the student makes themselves.
- The live run uses a Telegram group with a bot, where everyone has agreed to take part.
- A group with Advanced Chat Privacy on is left alone unless its admin turns the setting off. We never work around it with screenshots or copying.
- Homing messages only the student, never a group or a classmate.
- Live WhatsApp reading (an Android notification listener) comes after the hackathon, and only after checking the terms.

## Consequences
- Our real data lacks the official group. We say so in the README.
- For real users, chat privacy may hide the most important group. That's a product limit we state openly.
