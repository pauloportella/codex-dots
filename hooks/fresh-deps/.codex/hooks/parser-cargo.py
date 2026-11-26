import re

try:
    import tomllib
except ImportError:
    tomllib = None

CARGO_SECTIONS = ("dependencies", "dev-dependencies", "build-dependencies")


def extract_base_version(spec):
    match = re.search(
        r"(\d+)(?:\.(\d+))?(?:\.(\d+))?((?:-[A-Za-z0-9_.-]+)?(?:\+[A-Za-z0-9_.-]+)?)",
        spec,
    )
    if not match:
        return None
    return f"{match.group(1)}.{match.group(2) or '0'}.{match.group(3) or '0'}{match.group(4) or ''}"


def parse_entry(file_path, key, raw_spec, dep_type):
    if isinstance(raw_spec, str):
        version = extract_base_version(raw_spec)
        if not version:
            return None
        return {
            "manager": "cargo",
            "file_path": file_path,
            "name": key,
            "spec": raw_spec,
            "version": version,
            "dep_type": dep_type,
        }

    if not isinstance(raw_spec, dict):
        return None
    if "path" in raw_spec or "git" in raw_spec or bool(raw_spec.get("workspace")):
        return None

    version_spec = raw_spec.get("version")
    if not isinstance(version_spec, str):
        return None
    version = extract_base_version(version_spec)
    if not version:
        return None

    renamed = raw_spec.get("package")
    name = renamed.strip() if isinstance(renamed, str) and renamed.strip() else key
    return {
        "manager": "cargo",
        "file_path": file_path,
        "name": name,
        "spec": version_spec,
        "version": version,
        "dep_type": dep_type,
    }


def extract_table(file_path, table, dep_type):
    if not isinstance(table, dict):
        return []
    dependencies = []
    for key, raw_spec in table.items():
        if not isinstance(key, str):
            continue
        record = parse_entry(file_path, key, raw_spec, dep_type)
        if record:
            dependencies.append(record)
    return dependencies


def extract_dependencies(file_path, content):
    if tomllib is None:
        return []
    try:
        data = tomllib.loads(content)
    except Exception:
        return []

    dependencies = []
    for section in CARGO_SECTIONS:
        dependencies.extend(extract_table(file_path, data.get(section), section))

    workspace = data.get("workspace")
    if isinstance(workspace, dict):
        dependencies.extend(extract_table(file_path, workspace.get("dependencies"), "workspace.dependencies"))

    targets = data.get("target")
    if isinstance(targets, dict):
        for target_name, target_table in targets.items():
            if not isinstance(target_table, dict):
                continue
            for section in CARGO_SECTIONS:
                dependencies.extend(
                    extract_table(file_path, target_table.get(section), f"target.{target_name}.{section}")
                )

    return dependencies
