# Model Detection Sources

The skill detects models from multiple sources in this priority order:

## 1. Swift Code (ComponentDescriptor)

Highest priority. Looks for explicit `ComponentDescriptor` definitions:

```swift
let descriptor = ComponentDescriptor(
    id: "phi-3-mini",
    modelRepo: "mlx-community/phi-3-mini-instruct-4bit",
    ...
)
```

**Pattern**: `ComponentDescriptor(id: "...", modelRepo: "...")`

---

## 2. PROJECT.md (Cast/Voices Config)

If PROJECT.md exists, scans the `cast` section for voice configurations with model_repo:

```yaml
cast:
  - character: "Narrator"
    voices:
      Qwen3:
        provider_id: "acervo"
        voice_id: "qwen3-tts"
        model_repo: "mlx-community/Qwen3-TTS"
```

**Extraction**: Finds all `"model_repo"` entries under voices blocks.

---

## 3. Existing Workflows (.github/workflows/*.yml)

Extracts model info from existing CI workflows:

```yaml
env:
  MODEL_REPO: "mlx-community/Qwen3-Coder-Next-4bit"
  MODEL_ID: "qwen3-coder"
```

**Patterns**:
- `MODEL_REPO: "org/model-name"`
- `MODEL_ID: "model-id"`

---

## Deduplication

When the same model is found from multiple sources, the skill keeps only the first discovery (by priority above) and notes the source.

**Example output**:
```json
{
  "id": "qwen3",
  "model_repo": "mlx-community/Qwen3-Coder-Next-4bit",
  "model_slug": "mlx-community_Qwen3-Coder-Next-4bit",
  "source": "ensure-model-cdn.yml (workflow env)"
}
```

---

## When Detection Fails

If NO models are detected from any source but SwiftAcervo is imported, the skill:
- Reports status: `"partial"` (SwiftAcervo found but no model config)
- Does NOT generate a workflow (requires explicit model configuration)
- Suggests checking PROJECT.md or Swift code for ComponentDescriptor definitions

**Action for user**: Explicitly define models via one of the three sources above.
