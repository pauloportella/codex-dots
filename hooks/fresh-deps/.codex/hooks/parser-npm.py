import json
import re

NON_REGISTRY_PREFIXES = ("file:", "link:", "git:", "git+", "http://", "https://", "workspace:")


def extract_base_version(spec):
    cleaned = spec.strip().strip('"').strip("'")
    if cleaned.startswith(NON_REGISTRY_PREFIXES):
        return None
    match = re.search(
        r"(\d+)(?:\.(\d+))?(?:\.(\d+))?((?:-[A-Za-z0-9_.-]+)?(?:\+[A-Za-z0-9_.-]+)?)",
        cleaned,
    )
    if not match:
        return None
    return f"{match.group(1)}.{match.group(2) or '0'}.{match.group(3) or '0'}{match.group(4) or ''}"


def resolve_npm_target(name, cleaned):
    if not cleaned.startswith("npm:"):
        return name, cleaned
    target = cleaned[4:].strip()
    at_index = target.find("@", 1) if target.startswith("@") else target.find("@")
    if at_index <= 0:
        return None
    real_name = target[:at_index].strip()
    version_spec = target[at_index + 1 :].strip()
    if not real_name or not version_spec:
        return None
    return real_name, version_spec


def extract_dependencies(file_path, content):
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return []

    dependencies = []
    for dep_type in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        section = data.get(dep_type, {})
        if not isinstance(section, dict):
            continue
        for raw_name, spec in section.items():
            if not isinstance(spec, str):
                continue
            cleaned = spec.strip().strip('"').strip("'")
            if cleaned.startswith(NON_REGISTRY_PREFIXES):
                continue
            resolved = resolve_npm_target(raw_name, cleaned)
            if not resolved:
                continue
            real_name, version_spec = resolved
            if version_spec.startswith(NON_REGISTRY_PREFIXES):
                continue
            version = extract_base_version(version_spec)
            if version:
                dependencies.append(
                    {
                        "manager": "npm",
                        "file_path": file_path,
                        "name": real_name,
                        "spec": spec,
                        "version": version,
                        "dep_type": dep_type,
                    }
                )
    return dependencies
