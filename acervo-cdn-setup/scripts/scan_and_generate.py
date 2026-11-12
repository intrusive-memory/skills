#!/usr/bin/env python3
"""
ACERVO CDN Setup Scanner & Generator

Scans Swift repositories for SwiftAcervo model usage and generates
standardized ensure-model-cdn.yml workflows.
"""

import os
import re
import json
import subprocess
import sys
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, asdict

@dataclass
class DetectedModel:
    id: str
    model_repo: str
    model_slug: str
    source: str  # where detected from

@dataclass
class AuditResult:
    repo_path: str
    status: str  # compliant, partial, legacy, missing
    detected_models: List[DetectedModel]
    legacy_workflows: List[str]
    new_workflow_path: str

def find_swift_files(repo_path: str) -> List[str]:
    """Find all Swift source files in repo."""
    swift_files = []
    for root, dirs, files in os.walk(repo_path):
        # Skip build artifacts and dependencies
        dirs[:] = [d for d in dirs if d not in ['.build', 'Packages', '.git', 'node_modules']]
        for file in files:
            if file.endswith('.swift'):
                swift_files.append(os.path.join(root, file))
    return swift_files

def extract_component_descriptors(file_path: str) -> List[Tuple[str, str, str]]:
    """
    Extract ComponentDescriptor definitions from Swift file.
    Returns list of (id, modelRepo, source_file)
    """
    models = []
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        # Pattern: ComponentDescriptor(id: "...", modelRepo: "...", ...)
        # More flexible pattern to catch various formatting
        pattern = r'ComponentDescriptor\s*\(\s*id\s*:\s*"([^"]+)"[^)]*modelRepo\s*:\s*"([^"]+)"'
        matches = re.finditer(pattern, content, re.IGNORECASE)

        for match in matches:
            model_id = match.group(1)
            model_repo = match.group(2)
            # Convert repo path to slug (mlx-community/phi-3 → mlx-community_phi-3)
            model_slug = model_repo.replace('/', '_')
            models.append((model_id, model_repo, model_slug, file_path))
    except Exception as e:
        print(f"Warning: Could not parse {file_path}: {e}", file=sys.stderr)

    return models

def extract_models_from_project_md(repo_path: str) -> List[DetectedModel]:
    """Extract model info from PROJECT.md cast section."""
    models = []
    project_md = os.path.join(repo_path, 'PROJECT.md')

    if not os.path.exists(project_md):
        return models

    try:
        with open(project_md, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        # Look for voice provider config with model_repo
        # Example: "Qwen3": { "provider_id": "...", "voice_id": "...", "model_repo": "mlx-community/Qwen3-..." }
        pattern = r'"voices"\s*:\s*\{([^}]+)\}'
        match = re.search(pattern, content)

        if match:
            voices_block = match.group(1)
            # Extract model_repo entries
            repo_pattern = r'"model_repo"\s*:\s*"([^"]+)"'
            for repo_match in re.finditer(repo_pattern, voices_block):
                model_repo = repo_match.group(1)
                model_slug = model_repo.replace('/', '_')
                # Use first part of repo name as ID
                model_id = model_slug.split('_')[0] if '_' in model_slug else model_slug
                models.append(DetectedModel(
                    id=model_id,
                    model_repo=model_repo,
                    model_slug=model_slug,
                    source='PROJECT.md (voices config)'
                ))
    except Exception as e:
        print(f"Warning: Could not parse PROJECT.md: {e}", file=sys.stderr)

    return models

def extract_models_from_workflow(repo_path: str) -> List[DetectedModel]:
    """Extract model info from existing ensure-model-cdn.yml or similar workflows."""
    models = []
    workflows_dir = os.path.join(repo_path, '.github', 'workflows')

    if not os.path.exists(workflows_dir):
        return models

    for filename in os.listdir(workflows_dir):
        if not (filename.endswith('.yml') or filename.endswith('.yaml')):
            continue

        filepath = os.path.join(workflows_dir, filename)
        try:
            with open(filepath, 'r') as f:
                content = f.read()

            # Extract MODEL_REPO from env section
            pattern = r'MODEL_REPO\s*:\s*(["\']?)([^"\'\n]+)\1'
            for match in re.finditer(pattern, content):
                model_repo = match.group(2).strip()
                if model_repo and '/' in model_repo:
                    model_slug = model_repo.replace('/', '_')
                    model_id = model_slug.split('_')[0]
                    models.append(DetectedModel(
                        id=model_id,
                        model_repo=model_repo,
                        model_slug=model_slug,
                        source=f'{filename} (workflow env)'
                    ))

            # Also extract from MODEL_ID env var
            model_id_pattern = r'MODEL_ID\s*:\s*(["\']?)([^"\'\n]+)\1'
            model_repo_found = {m.id for m in models}
            for match in re.finditer(model_id_pattern, content):
                model_id = match.group(2).strip()
                if model_id and model_id not in model_repo_found:
                    # If no repo found, use a placeholder
                    models.append(DetectedModel(
                        id=model_id,
                        model_repo=f"unknown/{model_id}",
                        model_slug=f"unknown_{model_id}",
                        source=f'{filename} (MODEL_ID only)'
                    ))
        except Exception as e:
            print(f"Warning: Could not read {filepath}: {e}", file=sys.stderr)

    return models

def scan_for_swiftacervo(repo_path: str) -> Tuple[List[DetectedModel], bool]:
    """
    Scan repo for SwiftAcervo usage and extract model configurations from multiple sources.
    Returns (detected_models, has_swiftacervo)
    """
    swift_files = find_swift_files(repo_path)
    has_swiftacervo = False
    detected_models = []
    seen = {}  # model_id -> DetectedModel

    # Source 1: Check for SwiftAcervo imports and ComponentDescriptor
    for swift_file in swift_files:
        try:
            with open(swift_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()

            # Check for SwiftAcervo imports
            if 'import SwiftAcervo' in content or 'SwiftAcervo' in content:
                has_swiftacervo = True

            # Extract ComponentDescriptor definitions
            models = extract_component_descriptors(swift_file)
            for model_id, model_repo, model_slug, source in models:
                if model_id not in seen:
                    m = DetectedModel(
                        id=model_id,
                        model_repo=model_repo,
                        model_slug=model_slug,
                        source=os.path.relpath(source, repo_path)
                    )
                    seen[model_id] = m
        except Exception as e:
            print(f"Warning: Error scanning {swift_file}: {e}", file=sys.stderr)

    # Source 2: PROJECT.md
    for model in extract_models_from_project_md(repo_path):
        if model.id not in seen:
            seen[model.id] = model
        has_swiftacervo = True  # If there's a PROJECT.md with voices, assume SwiftAcervo

    # Source 3: Existing workflows
    for model in extract_models_from_workflow(repo_path):
        if model.id not in seen:
            seen[model.id] = model
        has_swiftacervo = True  # If there's an existing workflow, assume SwiftAcervo

    detected_models = list(seen.values())
    return detected_models, has_swiftacervo

def find_legacy_workflows(repo_path: str) -> List[str]:
    """Find existing R2/CDN upload workflows."""
    workflows_dir = os.path.join(repo_path, '.github', 'workflows')
    legacy = []

    if not os.path.exists(workflows_dir):
        return legacy

    legacy_patterns = [
        r'upload.*model',
        r'cdn.*upload',
        r'r2.*upload',
        r'model.*upload',
    ]

    for filename in os.listdir(workflows_dir):
        if not filename.endswith('.yml') and not filename.endswith('.yaml'):
            continue

        if filename == 'ensure-model-cdn.yml':
            continue

        filepath = os.path.join(workflows_dir, filename)
        try:
            with open(filepath, 'r') as f:
                content = f.read()

            # Check for R2/CDN patterns
            if any(pattern in content.lower() for pattern in ['r2_', 'cdn', 'model.*upload']):
                # Also check for actual upload logic (not just references)
                if re.search(r'R2_(?:BUCKET|ACCOUNT|KEY)', content, re.IGNORECASE):
                    legacy.append(filename)
        except Exception as e:
            print(f"Warning: Could not read {filepath}: {e}", file=sys.stderr)

    return legacy

def check_existing_workflow(repo_path: str) -> bool:
    """Check if ensure-model-cdn.yml already exists and is compliant."""
    workflow_path = os.path.join(repo_path, '.github', 'workflows', 'ensure-model-cdn.yml')
    return os.path.exists(workflow_path)

def audit_repo(repo_path: str) -> AuditResult:
    """Perform full audit of repository."""
    if not os.path.isdir(repo_path):
        raise ValueError(f"Repository path does not exist: {repo_path}")

    detected_models, has_swiftacervo = scan_for_swiftacervo(repo_path)
    legacy_workflows = find_legacy_workflows(repo_path)
    existing_workflow = check_existing_workflow(repo_path)

    # Determine status
    if not has_swiftacervo and not detected_models:
        status = "skip"  # No SwiftAcervo usage
    elif existing_workflow and not legacy_workflows:
        status = "compliant"
    elif legacy_workflows:
        status = "legacy"
    elif detected_models and not existing_workflow:
        status = "missing"
    else:
        status = "partial"

    workflow_path = os.path.join(repo_path, '.github', 'workflows', 'ensure-model-cdn.yml')

    return AuditResult(
        repo_path=repo_path,
        status=status,
        detected_models=detected_models,
        legacy_workflows=legacy_workflows,
        new_workflow_path=workflow_path
    )

def generate_workflow_yaml(models: List[DetectedModel]) -> str:
    """Generate ensure-model-cdn.yml content for detected models."""
    if not models:
        return ""

    # Single model case
    if len(models) == 1:
        model = models[0]
        return f"""name: Ensure Model on CDN (Midnight)

on:
  schedule:
    - cron: '0 0 * * *'  # Midnight UTC
  workflow_dispatch:

jobs:
  ensure-model-cdn:
    name: Upload Model to CDN
    runs-on: macos-26
    timeout-minutes: 240

    env:
      MODEL_ID: "{model.id}"
      MODEL_REPO: "{model.model_repo}"
      MODEL_SLUG: "{model.model_slug}"
      CDN_BASE: ${{{{ secrets.CDN_BASE_URL }}}}
      R2_BUCKET: ${{{{ secrets.R2_BUCKET }}}}
      R2_ACCOUNT_ID: ${{{{ secrets.R2_ACCOUNT_ID }}}}
      R2_ACCESS_KEY_ID: ${{{{ secrets.R2_ACCESS_KEY_ID }}}}
      R2_SECRET_ACCESS_KEY: ${{{{ secrets.R2_SECRET_ACCESS_KEY }}}}

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Install SwiftAcervo via Homebrew
        run: |
          brew tap intrusive-memory/tools
          brew install swiftacervo
          swiftacervo --version

      - name: Check if manifest exists on CDN
        id: check-manifest
        continue-on-error: true
        run: |
          HTTP_STATUS=$$(curl -s -o /dev/null -w "%{{http_code}}" \\
            "${{{{ env.CDN_BASE }}}}/models/${{{{ env.MODEL_SLUG }}}}/manifest.json")
          echo "status=$HTTP_STATUS" >> $GITHUB_OUTPUT
          if [ "$HTTP_STATUS" = "200" ]; then
            echo "Model manifest already on CDN — skipping upload"
          else
            echo "Model manifest not found — will download and upload"
          fi

      - name: Download model from HuggingFace
        if: steps.check-manifest.outputs.status != '200'
        run: |
          set -euo pipefail
          mkdir -p /tmp/model_cache/${{{{ env.MODEL_SLUG }}}}
          cd /tmp/model_cache/${{{{ env.MODEL_SLUG }}}}

          echo "Downloading ${{{{ env.MODEL_REPO }}}} from HuggingFace..."
          huggingface-cli download ${{{{ env.MODEL_REPO }}}} --repo-type model --local-dir .

      - name: Compute SHA-256 and upload to CDN
        if: steps.check-manifest.outputs.status != '200'
        run: |
          set -euo pipefail

          MODEL_DIR="/tmp/model_cache/${{{{ env.MODEL_SLUG }}}}"
          MANIFEST_FILE="/tmp/manifest.json"

          # Compute SHA-256 of all files
          echo "Computing checksums..."
          (cd "$MODEL_DIR" && find . -type f -exec sha256sum {{}} \\; > /tmp/hashes.txt)

          # Create manifest
          cat > "$MANIFEST_FILE" << 'EOF'
{{
            "model_id": "${{{{ env.MODEL_ID }}}}",
            "model_repo": "${{{{ env.MODEL_REPO }}}}",
            "uploaded_at": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
          }}
EOF

          # Upload to R2 via acervo
          echo "Uploading to CDN..."
          swiftacervo upload \\
            --bucket "${{{{ env.R2_BUCKET }}}}" \\
            --model-slug "${{{{ env.MODEL_SLUG }}}}" \\
            --model-path "$MODEL_DIR" \\
            --manifest "$MANIFEST_FILE"

          echo "✅ Model uploaded successfully"
"""

    # Multi-model case: use matrix strategy
    matrix_entries = []
    for model in models:
        matrix_entries.append(
            f'      - id: {model.id}\n'
            f'        repo: {model.model_repo}\n'
            f'        slug: {model.model_slug}'
        )

    matrix_yaml = '\n'.join(matrix_entries)

    return f"""name: Ensure Model on CDN (Midnight)

on:
  schedule:
    - cron: '0 0 * * *'  # Midnight UTC
  workflow_dispatch:

jobs:
  ensure-model-cdn:
    name: Upload Model to CDN
    runs-on: macos-26
    timeout-minutes: 240

    strategy:
      matrix:
        model:
{matrix_yaml}

    env:
      MODEL_ID: ${{{{ matrix.model.id }}}}
      MODEL_REPO: ${{{{ matrix.model.repo }}}}
      MODEL_SLUG: ${{{{ matrix.model.slug }}}}
      CDN_BASE: ${{{{ secrets.CDN_BASE_URL }}}}
      R2_BUCKET: ${{{{ secrets.R2_BUCKET }}}}
      R2_ACCOUNT_ID: ${{{{ secrets.R2_ACCOUNT_ID }}}}
      R2_ACCESS_KEY_ID: ${{{{ secrets.R2_ACCESS_KEY_ID }}}}
      R2_SECRET_ACCESS_KEY: ${{{{ secrets.R2_SECRET_ACCESS_KEY }}}}

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Install SwiftAcervo via Homebrew
        run: |
          brew tap intrusive-memory/tools
          brew install swiftacervo
          swiftacervo --version

      - name: Check if manifest exists on CDN
        id: check-manifest
        continue-on-error: true
        run: |
          HTTP_STATUS=$$(curl -s -o /dev/null -w "%{{http_code}}" \\
            "${{{{ env.CDN_BASE }}}}/models/${{{{ env.MODEL_SLUG }}}}/manifest.json")
          echo "status=$HTTP_STATUS" >> $GITHUB_OUTPUT
          if [ "$HTTP_STATUS" = "200" ]; then
            echo "Model manifest already on CDN — skipping upload"
          else
            echo "Model manifest not found — will download and upload"
          fi

      - name: Download model from HuggingFace
        if: steps.check-manifest.outputs.status != '200'
        run: |
          set -euo pipefail
          mkdir -p /tmp/model_cache/${{{{ env.MODEL_SLUG }}}}
          cd /tmp/model_cache/${{{{ env.MODEL_SLUG }}}}

          echo "Downloading ${{{{ env.MODEL_REPO }}}} from HuggingFace..."
          huggingface-cli download ${{{{ env.MODEL_REPO }}}} --repo-type model --local-dir .

      - name: Compute SHA-256 and upload to CDN
        if: steps.check-manifest.outputs.status != '200'
        run: |
          set -euo pipefail

          MODEL_DIR="/tmp/model_cache/${{{{ env.MODEL_SLUG }}}}"
          MANIFEST_FILE="/tmp/manifest.json"

          # Compute SHA-256 of all files
          echo "Computing checksums..."
          (cd "$MODEL_DIR" && find . -type f -exec sha256sum {{}} \\; > /tmp/hashes.txt)

          # Create manifest
          cat > "$MANIFEST_FILE" << 'EOF'
{{
            "model_id": "${{{{ env.MODEL_ID }}}}",
            "model_repo": "${{{{ env.MODEL_REPO }}}}",
            "uploaded_at": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
          }}
EOF

          # Upload to R2 via acervo
          echo "Uploading to CDN..."
          swiftacervo upload \\
            --bucket "${{{{ env.R2_BUCKET }}}}" \\
            --model-slug "${{{{ env.MODEL_SLUG }}}}" \\
            --model-path "$MODEL_DIR" \\
            --manifest "$MANIFEST_FILE"

          echo "✅ Model uploaded successfully"
"""

def main():
    if len(sys.argv) < 2:
        print("Usage: scan_and_generate.py <repo_path> [action]", file=sys.stderr)
        print("  action: audit (default), generate, commit", file=sys.stderr)
        sys.exit(1)

    repo_path = sys.argv[1]
    action = sys.argv[2] if len(sys.argv) > 2 else 'audit'

    try:
        result = audit_repo(repo_path)

        if action == 'audit':
            # Output audit result as JSON
            output = {
                'repo': result.repo_path,
                'status': result.status,
                'models': [asdict(m) for m in result.detected_models],
                'legacy_workflows': result.legacy_workflows,
                'workflow_path': result.new_workflow_path
            }
            print(json.dumps(output, indent=2))

        elif action == 'generate':
            if result.status == 'skip':
                print(f"No SwiftAcervo usage detected in {repo_path}", file=sys.stderr)
                sys.exit(1)

            if not result.detected_models:
                print(f"No models detected in {repo_path}", file=sys.stderr)
                sys.exit(1)

            # Generate workflow YAML
            yaml_content = generate_workflow_yaml(result.detected_models)
            print(yaml_content)

        else:
            print(f"Unknown action: {action}", file=sys.stderr)
            sys.exit(1)

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == '__main__':
    main()
