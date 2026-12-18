ALLOWED_ACCESS = {
    "claims_officer": [
        "shared",
        "claims_officer"
    ],
    "claims_reviewer": [
        "shared",
        "claims_officer",
        "claims_reviewer"
    ]
}


def get_allowed_access(role: str | None) -> list[str]:
    return ALLOWED_ACCESS.get(role, [])


def build_access_filter(
    role: str | None,
    source_types: list[str] | None = None,
    department: str | None = None,
    version: str | None = None,
    effective_date: str | None = None
) -> dict:

    allowed = get_allowed_access(role)

    if not allowed:
        raise PermissionError(
            "Missing or unknown role: access denied"
        )

    conditions = [
        {
            "access_level": {
                "$in": allowed
            }
        }
    ]

    if source_types:
        conditions.append({
            "source_type": {
                "$in": source_types
            }
        })

    if department:
        conditions.append({
            "department": department
        })

    if version:
        conditions.append({
            "version": version
        })

    if effective_date:
        conditions.append({
            "effective_date": effective_date
        })

    if len(conditions) == 1:
        return conditions[0]

    return {
        "$and": conditions
    }