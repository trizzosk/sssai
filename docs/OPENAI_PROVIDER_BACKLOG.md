# OpenAI Provider Support Backlog

**Status:** Planning  
**Date:** 2026-04-17  
**Scope:** Add OpenAI as an optional AI provider while preserving Anthropic support  
**Delivery Model:** Local markdown backlog tracked in-repo

---

## Executive Summary

This document defines the local implementation backlog for adding **dual-provider AI support** to the platform.

Current state:
- Anthropic/Claude is directly wired into the production scan loop and multiple secondary AI features.
- Provider, model, pricing, and reasoning assumptions are currently Claude-specific.
- Tests and deployment configuration also assume Anthropic.

Target state:
- The platform supports **Anthropic** and **OpenAI** as selectable providers.
- Provider choice can be configured at the platform level and optionally overridden per scan.
- The application uses a shared internal AI abstraction instead of vendor-specific SDK calls in business logic.

Non-goals for this work:
- Replacing Anthropic entirely
- Removing Claude support
- Changing repository visibility or using GitHub Issues

---

## Goals

1. Add OpenAI as a supported provider without regressing Anthropic behavior.
2. Make provider and model selection configurable.
3. Normalize tool-calling and usage handling behind an internal interface.
4. Preserve existing scan-agent behavior as much as possible.
5. Track work locally in markdown with issue-style tasks.

---

## Architecture Direction

Recommended direction:
- Introduce a provider-agnostic AI client layer.
- Define one internal message/tool schema for the app.
- Implement provider adapters for Anthropic and OpenAI.
- Move scan orchestration and helper features onto the shared abstraction.
- Add provider/model selection through config first, then API/UI surfaces.

Why this approach:
- Minimizes risk to the existing production scan loop.
- Avoids forking business logic by provider.
- Makes future providers possible without another major refactor.

---

## Milestones

### Milestone 1: Foundation
- Provider abstraction
- Canonical message/tool schema
- Provider-aware config

### Milestone 2: Production Agent Support
- Main scan loop migrated to abstraction
- OpenAI adapter implemented
- Capability validation added

### Milestone 3: Full Platform Coverage
- Secondary AI features migrated
- Per-scan provider selection supported
- Provider/model metadata persisted

### Milestone 4: Hardening and Rollout
- Tests refactored
- Dual-provider integration coverage added
- Docs and UI copy updated

---

## Implementation Order

1. AI-001
2. AI-002
3. AI-003
4. AI-004
5. AI-005
6. AI-006
7. AI-007
8. AI-008
9. AI-009
10. AI-010
11. AI-011
12. AI-012
13. AI-013
14. AI-014

---

## Backlog

## AI-001: Create Provider-Agnostic AI Client Interface

**Priority:** P0  
**Status:** done  
**Effort:** Medium  
**Depends on:** None

### Description

Introduce a shared internal AI interface that hides vendor-specific SDK details behind a stable contract. This interface should cover:
- simple text generation
- tool-calling turns
- usage extraction
- provider capability inspection

Anthropic should be migrated behind this interface first with no intended behavior change.

### Relevant areas

- [modules/agent/scan_agent.py](/Users/trizzo/Development/sssai/modules/agent/scan_agent.py:3184)
- [modules/config.py](/Users/trizzo/Development/sssai/modules/config.py:1)

### Acceptance Criteria

- A new internal AI provider module exists with a documented interface.
- Anthropic implementation uses the shared interface.
- `AI_PROVIDER=anthropic` preserves current behavior.
- Business logic can depend on the interface instead of directly constructing SDK clients.

---

## AI-002: Define Canonical Internal Message and Tool-Call Format

**Priority:** P0  
**Status:** done  
**Effort:** Medium  
**Depends on:** AI-001

### Description

Define one normalized internal schema for:
- assistant text output
- tool call requests
- tool results
- stop reasons / completion states
- usage metadata

This becomes the translation boundary between application logic and provider APIs.

### Acceptance Criteria

- Internal schema is documented in code and referenced by adapters.
- Anthropic `tool_use` / `tool_result` flows map cleanly to the internal schema.
- Scan orchestration code no longer depends on raw Anthropic response shapes.
- Usage fields are normalized consistently across providers.

---

## AI-003: Add OpenAI Provider Adapter Using Responses API

**Priority:** P0  
**Status:** done  
**Effort:** Medium  
**Depends on:** AI-001, AI-002

### Description

Implement an OpenAI provider adapter using the official Responses API and function-calling flow. The adapter should translate OpenAI function calls and outputs into the internal canonical format used by the app.

### Acceptance Criteria

- OpenAI adapter supports text-only requests.
- OpenAI adapter supports multi-step tool-calling loops.
- OpenAI usage metadata is mapped into the normalized usage schema.
- Model selection is configurable by tier or explicit model ID.

### Notes

OpenAI support should target current official capabilities for:
- Responses API
- function calling
- reasoning-capable models

---

## AI-004: Refactor Global AI Configuration to Be Provider-Aware

**Priority:** P0  
**Status:** done  
**Effort:** Medium  
**Depends on:** AI-001

### Description

Replace Claude-specific configuration assumptions with provider-aware settings.

Recommended config additions:
- `AI_PROVIDER`
- `OPENAI_API_KEY`
- provider-aware model tier defaults for:
  - `AI_MODEL_DISCOVERY`
  - `AI_MODEL_REASONING`
  - `AI_MODEL_CRITICAL`
  - `AI_MODEL_LIGHT`

### Acceptance Criteria

- Config supports `AI_PROVIDER=anthropic|openai`.
- Required API key validation is provider-aware.
- Tiered model config works independently of provider.
- Pricing and reasoning/thinking settings are provider-aware.
- Claude-specific defaults are isolated to Anthropic provider defaults.

### Relevant areas

- [modules/config.py](/Users/trizzo/Development/sssai/modules/config.py:1)
- [docker-compose.yml](/Users/trizzo/Development/sssai/docker-compose.yml:1)

---

## AI-005: Migrate Main Scan Agent to Provider Abstraction

**Priority:** P0  
**Status:** done  
**Effort:** High  
**Depends on:** AI-001, AI-002, AI-004

### Description

Refactor the production scan loop to use the provider abstraction instead of Anthropic SDK objects directly. Preserve scan behavior and tool execution flow while changing only the provider boundary and normalized message handling.

### Acceptance Criteria

- The production scan path no longer instantiates `anthropic.Anthropic()` directly.
- The scan loop uses the internal AI interface and canonical schema.
- Anthropic scans still execute successfully after migration.
- Token and cost tracking still works through normalized usage data.

### Relevant areas

- [modules/agent/scan_agent.py](/Users/trizzo/Development/sssai/modules/agent/scan_agent.py:3184)

---

## AI-006: Add Provider Capability Matrix and Runtime Validation

**Priority:** P0  
**Status:** done  
**Effort:** Medium  
**Depends on:** AI-003, AI-004

### Description

Add explicit capability checks so unsupported provider/model combinations are rejected before runtime. This should cover:
- tool calling
- reasoning / thinking controls
- output token controls
- any provider-specific constraints relevant to scan execution

### Acceptance Criteria

- Capability matrix exists for supported providers and model tiers.
- Invalid provider/model combinations fail before scan execution.
- Tool-calling requirement is validated for scan models.
- Reasoning-related settings are validated per provider.

---

## AI-007: Migrate Secondary AI Features to Shared Provider Layer

**Priority:** P1  
**Status:** done  
**Effort:** High  
**Depends on:** AI-003, AI-005

### Description

Port non-scan AI features to the shared provider interface so the entire platform can use either provider.

### In scope

- heartbeat summaries
- report executive brief generation
- scan chat replies
- campaign analysis
- posture commentary
- critic flows

### Acceptance Criteria

- Secondary AI features no longer depend directly on Anthropic SDK calls.
- Anthropic remains functional after migration.
- OpenAI can be selected through shared config.
- Fallback behavior remains intact where already present.

### Relevant areas

- [modules/heartbeat/service.py](/Users/trizzo/Development/sssai/modules/heartbeat/service.py:227)
- [modules/reports/executive_brief.py](/Users/trizzo/Development/sssai/modules/reports/executive_brief.py:199)
- [modules/api/main.py](/Users/trizzo/Development/sssai/modules/api/main.py:302)
- [modules/api/routes/campaigns.py](/Users/trizzo/Development/sssai/modules/api/routes/campaigns.py:228)
- [modules/agent/posture_score.py](/Users/trizzo/Development/sssai/modules/agent/posture_score.py:242)
- [modules/agent/critic_agent.py](/Users/trizzo/Development/sssai/modules/agent/critic_agent.py:110)

---

## AI-008: Support Provider and Model Selection in Scan Creation API

**Priority:** P1  
**Status:** done  
**Effort:** Medium  
**Depends on:** AI-004, AI-006

### Description

Allow new scans to optionally specify provider and model choices while preserving platform defaults.

Recommended rollout:
- phase 1: platform default + per-scan override
- phase 2: optional user-level preference

### Acceptance Criteria

- Scan creation API accepts optional provider/model override fields.
- Override values are validated against capability constraints.
- Platform defaults are applied when no override is provided.
- Invalid requests return clear API errors.

---

## AI-009: Persist Provider and Model Metadata on Scans

**Priority:** P1  
**Status:** done  
**Effort:** Small  
**Depends on:** AI-008

### Description

Persist the provider and selected model information used for each scan so runs are observable and reproducible.

### Acceptance Criteria

- Scan records store provider and model metadata.
- Report metadata includes provider and model used.
- Existing scan records remain backward-compatible.
- Historical scans can be inspected for provider/model provenance.

---

## AI-010: Add Admin/User Configuration Surface for Provider Defaults

**Priority:** P2  
**Status:** done  
**Effort:** Medium  
**Depends on:** AI-008, AI-009

### Description

Expose a platform-level configuration surface for selecting the default provider and default model tiers. User-level preferences are optional and should be added only if there is clear product value.

### Acceptance Criteria

- There is a documented platform-level way to configure default provider/model settings.
- Configuration changes apply to newly created scans.
- Secrets are not exposed through UI or API responses.
- User-level preference support is clearly included or explicitly deferred.

---

## AI-011: Update Container and Deployment Configuration for Dual Providers

**Priority:** P1  
**Status:** done  
**Effort:** Medium  
**Depends on:** AI-003, AI-004

### Description

Update runtime dependencies and deployment configuration so Anthropic and OpenAI can both be supported cleanly.

### Acceptance Criteria

- Runtime images include required OpenAI SDK dependencies.
- Deployment config supports both `ANTHROPIC_API_KEY` and `OPENAI_API_KEY`.
- Startup validation clearly reports missing provider credentials.
- Anthropic-only deployments continue to work.

### Relevant areas

- [docker-compose.yml](/Users/trizzo/Development/sssai/docker-compose.yml:1)
- [docker/Dockerfile.worker](/Users/trizzo/Development/sssai/docker/Dockerfile.worker:99)
- [docker/Dockerfile.api](/Users/trizzo/Development/sssai/docker/Dockerfile.api:16)
- [docker/Dockerfile.heartbeat](/Users/trizzo/Development/sssai/docker/Dockerfile.heartbeat:1)

---

## AI-012: Refactor Tests to Be Provider-Neutral

**Priority:** P1  
**Status:** done  
**Effort:** Medium  
**Depends on:** AI-005, AI-007

### Description

Refactor tests away from direct Anthropic patching and toward the internal AI interface. Provider-specific adapter behavior should be tested separately from app behavior.

### Acceptance Criteria

- Core tests mock the shared AI interface instead of `anthropic.Anthropic`.
- Anthropic adapter has dedicated tests.
- OpenAI adapter has dedicated tests.
- Existing AI-related test coverage remains at least equivalent.

### Notes

Current codebase includes many Anthropic-specific patches in tests and will need a staged migration.

---

## AI-013: Add Dual-Provider Integration Tests

**Priority:** P2  
**Status:** done  
**Effort:** Medium  
**Depends on:** AI-011, AI-012

### Description

Add integration coverage to verify that core workflows function under either provider selection.

### Acceptance Criteria

- Integration test plan covers Anthropic and OpenAI.
- At least one scan-loop smoke test exists for each provider.
- At least one helper-feature smoke test exists for each provider.
- Provider selection is exercised through production-like configuration paths.

---

## AI-014: Update Documentation and UI Copy for Multi-Provider Support

**Priority:** P1  
**Status:** done  
**Effort:** Small  
**Depends on:** AI-010, AI-011

### Description

Update setup docs, configuration docs, and user-facing UI copy so the platform no longer reads as Claude-only.

### Acceptance Criteria

- README and configuration docs describe both providers.
- Environment variable examples include Anthropic and OpenAI options.
- Claude-only UI copy is removed or generalized.
- Provider selection and fallback behavior are documented.

### Relevant areas

- [docs/configuration.md](/Users/trizzo/Development/sssai/docs/configuration.md:1)
- [docs/installation.md](/Users/trizzo/Development/sssai/docs/installation.md:1)
- [frontend/src/components/SecurityAdvisorChat.jsx](/Users/trizzo/Development/sssai/frontend/src/components/SecurityAdvisorChat.jsx:246)

---

## Risk Notes

### Highest-risk implementation area

The main scan loop is the highest-risk part of the migration because it currently depends on Anthropic-specific:
- response structure
- tool stop reasons
- tool result message pairing
- token usage extraction

### Practical caution

This platform exposes a large tool surface to the agent. Provider adapters should avoid leaking provider-specific assumptions into orchestration logic, and capability validation should fail fast when a selected model is not suitable for the scan loop.

---

## Local Tracking Conventions

Use the following status values in this document:
- `todo`
- `ready`
- `in_progress`
- `blocked`
- `done`

Recommended priority meanings:
- `P0`: required for foundation or production path
- `P1`: important for platform completeness
- `P2`: useful hardening or follow-up work

---

## Completion Definition

This effort should be considered complete when:
- Anthropic and OpenAI are both supported providers
- provider selection is configurable
- production scan execution works through the shared provider layer
- secondary AI features use the same abstraction
- tests and docs reflect the dual-provider architecture
