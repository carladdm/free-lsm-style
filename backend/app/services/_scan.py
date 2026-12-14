def scan_all(table, **kwargs) -> list[dict]:
    """Scan completo siguiendo la paginación de DynamoDB (1 MB por página)."""
    items: list[dict] = []
    while True:
        resp = table.scan(**kwargs)
        items.extend(resp.get("Items", []))
        if "LastEvaluatedKey" not in resp:
            return items
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
